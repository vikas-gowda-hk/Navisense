"""Home summary, weather, wildlife, traffic, community reports, emergency and notifications."""
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.deps import CurrentUser, Db
from app.core.clock import to_ist, utcnow
from app.core.config import get_settings
from app.core.errors import AppError, not_found
from app.core.ratelimit import rate_limit
from app.models import CommunityReport, EmergencyContact, EmergencyEvent, TrafficIncident, WildlifeReport, WildlifeSpecies
from app.repositories import notifications as notification_repo
from app.schemas.requests import CloseEvent, ContactIn, ForecastIn, SosIn, WildlifeIn
from app.services import announce, community, emergency, mailer, risk, traffic, uploads, wildlife
from app.services.geo import distance_m
from app.services.intelligence import IntelligenceEngine
from app.services.live import live_fleet
from app.services.network import get_network
from app.services.notifications import as_dict
from app.services.weather import weather_service
from ml.predict import model_info, predict_recovery
from simulation.engine import simulator

router = APIRouter()
Lat = Annotated[float, Query(ge=-90, le=90)]
Lon = Annotated[float, Query(ge=-180, le=180)]


# ---- home ----------------------------------------------------------------------------------------

def _all_alerts(db) -> list[dict]:
    """Active alerts from all modules in one shape, for the map and the home screen."""
    engine = IntelligenceEngine(db)
    roads, out = engine.network.by_id, []
    for road_id, hazards in engine.hazards.items():
        road = roads[road_id]
        for report, species in hazards.wildlife:
            from_m, to_m = wildlife.public_stretch(road, report.chainage_m)
            out.append({"id": f"w{report.id}", "category": "wildlife", "status": report.status,
                        "severity": "critical" if report.status == "verified" else "caution",
                        "text": wildlife.alert_text(report, species, road), "road": road.slug, "is_simulated": report.is_simulated,
                        "at": report.seen_at, "point": road.line.at((from_m + to_m) / 2)})  # middle of the stretch, not the spot
        for incident in hazards.incidents:
            out.append({"id": f"i{incident.id}", "category": "accident" if incident.kind == "accident" else "traffic",
                        "status": "active", "severity": "warning", "text": traffic.alert_text(incident, road),
                        "road": road.slug, "is_simulated": incident.is_simulated, "at": incident.created_at,
                        "point": road.line.at(incident.chainage_m)})
        for report in hazards.reports:
            alert = community.view(report, road)
            out.append({"id": f"r{report.id}", "category": "closure" if report.category == "closure" else "traffic",
                        "status": "approved", "severity": "critical" if report.category == "closure" else "warning",
                        "text": {"title": announce.INCIDENT[report.category],
                                 "body": {"en": report.description, "kn": report.description}},
                        "road": road.slug, "is_simulated": report.is_simulated, "at": report.created_at,
                        "point": (alert["lat"], alert["lon"])})
    return out


@router.get("/dashboard", tags=["Home"])
def dashboard(db: Db, lat: Lat = 12.2958, lon: Lon = 76.6394):
    engine = IntelligenceEngine(db)
    now = utcnow()
    weather_service.prefetch([(lat, lon)])
    alerts = _all_alerts(db)
    for a in alerts:
        a["distance_km"] = round(distance_m((lat, lon), a["point"]) / 1000)
        a["point"], a["at"] = [round(v, 5) for v in a["point"]], a["at"].isoformat()
    alerts.sort(key=lambda a: a["distance_km"])
    local_roads = [r for r in engine.network.roads.values() if r.line.locate(lat, lon)[1] < 40_000 and r.coverage == "full"]
    jam = [traffic.typical_congestion(r, now) for r in local_roads] or [0]
    weather = weather_service.at(lat, lon, now)
    ghat_vehicles = [v for v in live_fleet.all() if v.in_ghat]
    return {"near": engine.network.nearest_place(lat, lon).name, "weather": weather.dict(),
            "traffic": {"level": round(sum(jam) / len(jam)), "source": "typical_pattern",
                        "incidents": len(traffic.active_incidents(db))},
            "ghat_vehicles": len(ghat_vehicles), "alerts": alerts, "simulation": simulator.status != "stopped"}


@router.get("/config", tags=["Home"])
def public_config():
    s = get_settings()
    return {"demo_mode": s.demo_mode, "weather_provider": s.weather_provider, "email_configured": mailer.is_configured(),
            "ai_summary": bool(s.llm_base_url and s.llm_api_key and s.llm_model)}


# ---- weather -------------------------------------------------------------------------------------

@router.get("/weather/overview", tags=["Weather"])
def weather_overview(db: Db, vehicle: Literal["motorcycle", "car", "bus", "truck"] = "motorcycle"):
    """Ghats and forests first: that is where weather is most dangerous."""
    network, now = get_network(db), utcnow()
    config = IntelligenceEngine(db).config
    special = [r for r in network.roads.values() if (r.ghat or r.forest) and r.coverage == "full"]
    middle = {r.slug: r.line.at(r.length_km * 500) for r in special}
    weather_service.prefetch(list(middle.values()))
    out = []
    for road in special:
        hours = []
        for h in range(0, 24, 3):
            w = weather_service.at(*middle[road.slug], now + timedelta(hours=h), ghat=bool(road.ghat))
            score = risk.weather_risk(w.rain_mm, w.visibility_m, w.wind_kmh, road.road_class, vehicle)
            hours.append(w.dict() | {"at": (now + timedelta(hours=h)).isoformat(), "risk": round(score),
                                     "level": risk.level(score, config)})
        out.append({"road": road.slug, "kind": "ghat" if road.ghat else "forest", "lat": middle[road.slug][0],
                    "lon": middle[road.slug][1], "name": (road.ghat or road.forest)["name"], "road_name": road.name, "hours": hours})
    return sorted(out, key=lambda r: -max(h["risk"] for h in r["hours"][:3]))


@router.get("/weather/at", tags=["Weather"])
def weather_at(lat: Lat, lon: Lon):
    weather_service.prefetch([(lat, lon)])
    now = utcnow()
    return [weather_service.at(lat, lon, now + timedelta(hours=h)).dict() | {"at": (now + timedelta(hours=h)).isoformat()}
            for h in range(0, 24, 2)]


# ---- wildlife ------------------------------------------------------------------------------------

@router.get("/wildlife/species", tags=["Wildlife"])
def species(db: Db):
    return [{"code": s.code, "name": {"en": s.name_en, "kn": s.name_kn}, "ttl_minutes": s.ttl_minutes, "risk": s.risk,
             "is_sensitive": s.is_sensitive} for s in db.scalars(select(WildlifeSpecies).order_by(WildlifeSpecies.id))]


@router.get("/wildlife", tags=["Wildlife"])
def wildlife_alerts(db: Db):
    roads = get_network(db).by_id
    return [wildlife.public_view(r, s, roads.get(r.road_id)) for r, s in wildlife.active_reports(db)]


@router.post("/wildlife", status_code=201, tags=["Wildlife"], dependencies=[Depends(rate_limit("wildlife", 10, 600))])
def report_wildlife(body: WildlifeIn, user: CurrentUser, db: Db):
    seen = to_ist(body.seen_at) if body.seen_at else None
    report = wildlife.create(db, user, body.species, body.lat, body.lon, seen, body.heading, body.note or None)
    announce.new_wildlife(db, report)
    return wildlife.public_view(report, db.get(WildlifeSpecies, report.species_id), get_network(db).by_id.get(report.road_id))


@router.get("/wildlife/mine", tags=["Wildlife"])
def my_wildlife(user: CurrentUser, db: Db):
    roads = get_network(db).by_id
    rows = db.execute(select(WildlifeReport, WildlifeSpecies).join(WildlifeSpecies)
                      .where(WildlifeReport.reporter_id == user.id).order_by(WildlifeReport.created_at.desc()).limit(30))
    return [wildlife.public_view(r, s, roads.get(r.road_id)) | {"animal": wildlife.animal_name(s, public=False)} for r, s in rows]


# ---- traffic -------------------------------------------------------------------------------------

@router.get("/traffic/overview", tags=["Traffic"])
def traffic_overview(db: Db):
    network, now = get_network(db), utcnow()
    start = to_ist(now).replace(minute=0, second=0, microsecond=0)
    hour0 = start.replace(hour=0)
    main = ["blr-nlm", "shiradi-ghat", "gpt-bandipur"]
    return {
        "incidents": [traffic.view(i, network.by_id[i.road_id]) for i in traffic.active_incidents(db)],
        "roads": [{"road": r.slug, "name": r.name, "from": network.places[r.start].name, "to": network.places[r.end].name,
                   "level": round(traffic.typical_congestion(r, now))}
                  for r in network.roads.values() if r.coverage == "full"],
        "pattern": [{"hour": h, **{s: round(traffic.typical_congestion(network.roads[s], hour0 + timedelta(hours=h))) for s in main}}
                    for h in range(24)],
        "pattern_roads": [{"road": s, "name": network.roads[s].name, "from": network.places[network.roads[s].start].name,
                           "to": network.places[network.roads[s].end].name} for s in main],
        "model": model_info(), "source": "typical_pattern"}


@router.get("/traffic/incidents/{incident_id}", tags=["Traffic"])
def incident_detail(incident_id: int, db: Db):
    incident = db.get(TrafficIncident, incident_id)
    if incident is None:
        raise not_found("Incident")
    return traffic.view(incident, get_network(db).by_id[incident.road_id]) | {
        "history": simulator.queue_history.get(incident_id, [])}


@router.post("/traffic/forecast", tags=["Traffic"])
def forecast(body: ForecastIn):
    """Try your own numbers. Returns a range in minutes."""
    return predict_recovery(body.model_dump() | {"is_weekend": int(body.is_weekend)}) | {"model": model_info()}


# ---- community reports -----------------------------------------------------------------------------

@router.get("/reports", tags=["Community reports"])
def approved_reports(db: Db):
    roads = get_network(db).by_id
    return [community.view(r, roads.get(r.road_id)) for r in community.approved(db)]


@router.get("/reports/mine", tags=["Community reports"])
def my_reports(user: CurrentUser, db: Db):
    roads = get_network(db).by_id
    rows = db.scalars(select(CommunityReport).where(CommunityReport.reporter_id == user.id)
                      .order_by(CommunityReport.created_at.desc()).limit(30))
    return [community.view(r, roads.get(r.road_id)) for r in rows]


@router.post("/reports", status_code=201, tags=["Community reports"],
             dependencies=[Depends(rate_limit("reports", 10, 600))])
def add_report(user: CurrentUser, db: Db,
               category: Annotated[Literal["construction", "diversion", "closure", "breakdown", "accident", "blockage",
                                           "restriction", "hazard"], Form()],
               description: Annotated[str, Form(min_length=5, max_length=500)],
               lat: Annotated[float, Form(ge=-90, le=90)], lon: Annotated[float, Form(ge=-180, le=180)],
               image: Annotated[UploadFile | None, File()] = None):
    if len(description.strip()) < 5:
        raise AppError("too_short", "Describe the problem in a few words.", 422)
    name = None
    if image is not None and image.filename:
        name = uploads.save_image(image.file.read(get_settings().max_upload_mb * 1024 * 1024 + 1))
    report = community.create(db, user, category, description, lat, lon, name)
    return community.view(report, get_network(db).by_id.get(report.road_id))


@router.get("/reports/images/{name}", tags=["Community reports"])
def report_image(name: str):
    return FileResponse(uploads.image_path(name), media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})


# ---- emergency -------------------------------------------------------------------------------------

def _contact(c: EmergencyContact) -> dict:
    return {"id": c.id, "name": c.name, "relation": c.relation, "email": c.email, "phone": c.phone}


@router.get("/emergency/contacts", tags=["Emergency"])
def contacts(user: CurrentUser, db: Db):
    return [_contact(c) for c in db.scalars(select(EmergencyContact).where(EmergencyContact.user_id == user.id)
                                            .order_by(EmergencyContact.id))]


@router.post("/emergency/contacts", status_code=201, tags=["Emergency"])
def add_contact(body: ContactIn, user: CurrentUser, db: Db):
    if len(contacts(user, db)) >= 5:
        raise AppError("too_many", "You can save up to 5 contacts.", 409)
    contact = EmergencyContact(user_id=user.id, **body.model_dump())
    db.add(contact)
    db.commit()
    return _contact(contact)


@router.delete("/emergency/contacts/{contact_id}", status_code=204, tags=["Emergency"])
def delete_contact(contact_id: int, user: CurrentUser, db: Db):
    contact = db.get(EmergencyContact, contact_id)
    if contact is None or contact.user_id != user.id:
        raise not_found("Contact")
    db.delete(contact)
    db.commit()


@router.post("/emergency/sos", status_code=201, tags=["Emergency"], dependencies=[Depends(rate_limit("sos", 10, 300))])
def sos(body: SosIn, user: CurrentUser, db: Db):
    return emergency.view(emergency.raise_sos(db, user, **body.model_dump()))


@router.get("/emergency/events", tags=["Emergency"])
def my_events(user: CurrentUser, db: Db):
    return [emergency.view(e) for e in db.scalars(select(EmergencyEvent).where(EmergencyEvent.user_id == user.id)
                                                  .order_by(EmergencyEvent.created_at.desc()).limit(20))]


@router.post("/emergency/events/{event_id}/close", tags=["Emergency"])
def close_event(event_id: int, body: CloseEvent, user: CurrentUser, db: Db):
    return emergency.view(emergency.close(db, user, event_id, body.status))


# ---- notifications ---------------------------------------------------------------------------------

@router.get("/notifications", tags=["Notifications"])
def my_notifications(user: CurrentUser, db: Db):
    return {"unread": notification_repo.unread_count(db, user), "items": [as_dict(n) for n in notification_repo.latest(db, user)]}


@router.post("/notifications/read", status_code=204, tags=["Notifications"])
def read_all(user: CurrentUser, db: Db):
    notification_repo.mark_read(db, user)


@router.post("/notifications/{notification_id}/read", status_code=204, tags=["Notifications"])
def read_one(notification_id: int, user: CurrentUser, db: Db):
    notification_repo.mark_read(db, user, notification_id)
