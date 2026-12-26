"""Wildlife reports: trust, expiry and what the public is allowed to see."""
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.errors import AppError, not_found
from app.models import User, VerificationRecord, WildlifeReport, WildlifeSpecies
from app.models.common import lat_lon, point
from app.services import audit
from app.services.geo import distance_m
from app.services.messages import LARGE_ANIMAL, say
from app.services.network import RoadInfo, get_network
from app.services.realtime import hub

# How much we trust a report before anyone checks it (assumptions, see docs/risk-scoring.md).
REPORTER_TRUST = {"administrator": 0.95, "verified_reporter": 0.75, "fleet_operator": 0.6,
                  "vehicle_contributor": 0.4, "traveller": 0.35}
STATUS_FOR_ROLE = {"administrator": "verified", "verified_reporter": "under_review", "fleet_operator": "under_review"}
TTL_FACTOR = {"verified": 1.0, "under_review": 0.75, "unverified": 0.5}
ACTIVE = ("unverified", "under_review", "verified")
SUPPORT_RADIUS_M, SUPPORT_MINUTES, SUPPORT_BONUS = 2500, 60, 0.2
ALERT_CONFIDENCE = 0.6  # unverified reports below this appear on the map but send no alert


def animal_name(species: WildlifeSpecies, public: bool = True) -> dict:
    if public and species.is_sensitive:
        return LARGE_ANIMAL
    return {"en": species.name_en.lower() if species.code != "other" else "wild animal", "kn": species.name_kn}


def expiry(species: WildlifeSpecies, status: str, seen_at: datetime) -> datetime:
    return seen_at + timedelta(minutes=species.ttl_minutes * TTL_FACTOR.get(status, 1.0))


def expire_old(db: Session) -> int:
    count = db.execute(update(WildlifeReport).where(WildlifeReport.status.in_(ACTIVE),
                                                    WildlifeReport.expires_at <= utcnow()).values(status="expired")).rowcount
    db.commit()
    return count


def active_reports(db: Session) -> list[tuple[WildlifeReport, WildlifeSpecies]]:
    """Checks the time itself, so a late clean-up job can never leave an old alert active."""
    return list(db.execute(select(WildlifeReport, WildlifeSpecies).join(WildlifeSpecies).where(
        WildlifeReport.status.in_(ACTIVE), WildlifeReport.expires_at > utcnow())
        .order_by(WildlifeReport.seen_at.desc())))


def create(db: Session, reporter: User | None, species_code: str, lat: float, lon: float, seen_at: datetime | None = None,
           heading: str | None = None, note: str | None = None, is_simulated: bool = False,
           reporter_type: str | None = None) -> WildlifeReport:
    species = db.scalar(select(WildlifeSpecies).where(WildlifeSpecies.code == species_code))
    if species is None:
        raise not_found("Animal type")
    now = utcnow()
    seen_at = seen_at or now
    if seen_at > now + timedelta(minutes=2) or seen_at < now - timedelta(hours=6):
        raise AppError("bad_time", "The sighting time must be within the last 6 hours.", 422)
    reporter_type = reporter_type or (reporter.role_name if reporter else "traveller")
    status = STATUS_FOR_ROLE.get(reporter_type, "unverified")
    near = get_network(db).nearest_road(lat, lon)

    confidence = REPORTER_TRUST.get(reporter_type, 0.35)
    supporters = set()
    for other, other_species in active_reports(db):
        close = distance_m((lat, lon), lat_lon(other.geom)) <= SUPPORT_RADIUS_M
        recent = abs((seen_at - other.seen_at).total_seconds()) <= SUPPORT_MINUTES * 60
        if other_species.id == species.id and close and recent and (reporter is None or other.reporter_id != reporter.id):
            supporters.add(other.reporter_id)
            other.confidence = min(0.95, other.confidence + SUPPORT_BONUS)
    confidence = min(0.95, confidence + SUPPORT_BONUS * len(supporters))

    report = WildlifeReport(
        species_id=species.id, reporter_id=reporter.id if reporter else None, reporter_type=reporter_type,
        geom=point(lat, lon), road_id=near[0].id if near else None, chainage_m=near[1] if near else None,
        heading=heading, note=note, status=status, confidence=confidence, seen_at=seen_at, created_at=now,
        expires_at=expiry(species, status, seen_at), is_simulated=is_simulated)
    db.add(report)
    db.flush()
    audit.record(db, reporter, "wildlife.report", f"wildlife:{report.id}", species=species.code, simulated=is_simulated)
    db.commit()
    hub.publish({"type": "changed", "what": "wildlife"})
    return report


def set_status(db: Session, admin: User, report_id: int, status: str, note: str | None = None,
               expires_in_minutes: int | None = None) -> WildlifeReport:
    report = db.get(WildlifeReport, report_id)
    if report is None:
        raise not_found("Report")
    species = db.get(WildlifeSpecies, report.species_id)
    old, report.status = report.status, status
    if status == "verified":
        report.confidence = 0.95
    if status in ACTIVE:
        now = utcnow()
        report.expires_at = (now + timedelta(minutes=expires_in_minutes) if expires_in_minutes
                             else expiry(species, status, report.seen_at))
        if report.expires_at <= now:
            db.rollback()
            raise AppError("already_expired", "This sighting is too old. Set a new expiry time to keep it active.", 409)
    db.add(VerificationRecord(report_type="wildlife", report_id=report.id, admin_id=admin.id, from_status=old,
                              to_status=status, note=note))
    audit.record(db, admin, "wildlife.review", f"wildlife:{report.id}", before=old, after=status)
    db.commit()
    hub.publish({"type": "changed", "what": "wildlife"})
    return report


def alert_text(report: WildlifeReport, species: WildlifeSpecies, road: RoadInfo) -> dict:
    where = road.forest["name"] if road.forest else road.name
    return say("wildlife_verified" if report.status == "verified" else "wildlife_unverified",
               animal=animal_name(species), road=where)


def public_stretch(road: RoadInfo, chainage_m: float) -> tuple[float, float]:
    """The fixed stretch that contains the sighting. At least 3 km, also on ghats with short segments."""
    from_m, to_m = road.segment_at(chainage_m)
    if to_m - from_m >= 3000:
        return from_m, to_m
    total = road.length_km * 1000
    blocks = max(1, int(total // 3000))
    size = total / blocks
    block = min(blocks - 1, int(chainage_m // size))
    return block * size, (block + 1) * size


def public_view(report: WildlifeReport, species: WildlifeSpecies, road: RoadInfo | None) -> dict:
    """Shows a road stretch, never the exact spot. This protects animals from poachers and crowds."""
    now = utcnow()
    minutes = (now - report.seen_at).total_seconds() / 60
    view = {
        "id": report.id, "animal": animal_name(species), "species": "sensitive" if species.is_sensitive else species.code,
        "status": report.status, "confidence": round(report.confidence, 2), "is_simulated": report.is_simulated,
        "seen_minutes_ago": round(minutes / 10) * 10, "expires_at": report.expires_at.isoformat(), "heading": report.heading,
        "road": None, "place": None, "stretch": None,
    }
    if road is not None and report.chainage_m is not None:
        from_m, to_m = public_stretch(road, report.chainage_m)
        view |= {"road": road.slug, "place": road.forest["name"] if road.forest else {"en": road.name, "kn": road.name},
                 "stretch": road.line.part(from_m, to_m)}
    return view


def admin_view(report: WildlifeReport, species: WildlifeSpecies, road: RoadInfo | None, exact: bool = True) -> dict:
    """`exact=False` is for the shared demo administrator: the place is rounded to about 10 km."""
    lat, lon = lat_lon(report.geom)
    if not exact:
        lat, lon = round(lat, 1), round(lon, 1)
    return public_view(report, species, road) | {
        "animal": animal_name(species, public=False), "species": species.code, "is_sensitive": species.is_sensitive,
        "lat": lat, "lon": lon, "note": report.note if exact else None, "reporter_type": report.reporter_type,
        "seen_at": report.seen_at.isoformat()}
