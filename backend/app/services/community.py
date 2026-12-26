"""Road reports from users, and the administrator's review of them."""
from datetime import timedelta

from geoalchemy2 import Geography
from sqlalchemy import cast, func, select, update
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.errors import not_found
from app.models import CommunityReport, User, VerificationRecord
from app.models.common import lat_lon, point
from app.services import audit
from app.services.network import RoadInfo, get_network
from app.services.realtime import hub

HOURS_VALID = {"construction": 24 * 14, "diversion": 24 * 3, "closure": 24, "breakdown": 4, "accident": 4,
               "blockage": 6, "restriction": 24 * 2, "hazard": 24}
DUPLICATE_RADIUS_M, DUPLICATE_HOURS = 500, 3
OPEN = ("pending", "approved")


def expire_old(db: Session) -> int:
    count = db.execute(update(CommunityReport).where(CommunityReport.status.in_(OPEN),
                                                     CommunityReport.expires_at <= utcnow()).values(status="expired")).rowcount
    db.commit()
    return count


def find_duplicate(db: Session, category: str, lat: float, lon: float) -> CommunityReport | None:
    """PostGIS measures the distance on the globe, in metres."""
    here = cast(func.ST_GeomFromEWKT(point(lat, lon)), Geography)
    return db.scalar(select(CommunityReport).where(
        CommunityReport.category == category, CommunityReport.status.in_(OPEN), CommunityReport.duplicate_of.is_(None),
        CommunityReport.created_at > utcnow() - timedelta(hours=DUPLICATE_HOURS),
        func.ST_DWithin(cast(CommunityReport.geom, Geography), here, DUPLICATE_RADIUS_M))
        .order_by(CommunityReport.created_at).limit(1))


def create(db: Session, reporter: User, category: str, description: str, lat: float, lon: float,
           image_name: str | None = None) -> CommunityReport:
    near = get_network(db).nearest_road(lat, lon)
    duplicate = find_duplicate(db, category, lat, lon)
    now = utcnow()
    report = CommunityReport(
        reporter_id=reporter.id, category=category, description=description.strip(), geom=point(lat, lon),
        road_id=near[0].id if near else None, chainage_m=near[1] if near else None, image_name=image_name,
        status="pending", duplicate_of=duplicate.id if duplicate else None, created_at=now,
        expires_at=now + timedelta(hours=HOURS_VALID[category]))
    db.add(report)
    db.flush()
    audit.record(db, reporter, "report.create", f"report:{report.id}", category=category)
    db.commit()
    hub.publish({"type": "changed", "what": "reports"})
    return report


def review(db: Session, admin: User, report_id: int, status: str, note: str | None = None,
           expires_in_hours: int | None = None) -> CommunityReport:
    report = db.get(CommunityReport, report_id)
    if report is None:
        raise not_found("Report")
    old, report.status = report.status, status
    if admin.is_demo:
        report.image_name = None  # anyone can be the demo administrator, so its approval never publishes a photo
    if expires_in_hours:
        report.expires_at = utcnow() + timedelta(hours=expires_in_hours)
    db.add(VerificationRecord(report_type="community", report_id=report.id, admin_id=admin.id, from_status=old,
                              to_status=status, note=note))
    audit.record(db, admin, "report.review", f"report:{report.id}", before=old, after=status)
    db.commit()
    hub.publish({"type": "changed", "what": "reports"})
    return report


def approved(db: Session) -> list[CommunityReport]:
    return list(db.scalars(select(CommunityReport).where(
        CommunityReport.status == "approved", CommunityReport.expires_at > utcnow())
        .order_by(CommunityReport.created_at.desc())))


def view(report: CommunityReport, road: RoadInfo | None) -> dict:
    lat, lon = lat_lon(report.geom)
    return {"id": report.id, "category": report.category, "description": report.description, "lat": lat, "lon": lon,
            "road": road.slug if road else None, "road_name": road.name if road else None,
            "km": round(report.chainage_m / 1000, 1) if report.chainage_m is not None else None,
            "image": f"/api/reports/images/{report.image_name}" if report.image_name else None, "status": report.status,
            "duplicate_of": report.duplicate_of, "created_at": report.created_at.isoformat(),
            "expires_at": report.expires_at.isoformat(), "is_simulated": report.is_simulated}
