"""Traffic: typical patterns, incidents and how long a jam may last."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import to_ist, utcnow
from app.core.errors import not_found
from app.models import TrafficIncident, User
from app.models.common import lat_lon, point
from app.services import audit
from app.services.messages import INCIDENT, say
from app.services.network import RoadInfo, get_network
from app.services.realtime import hub
from ml.predict import predict_recovery
from ml.queue_model import HOURLY, INCIDENTS

CLASS_LOAD = {"expressway": 0.6, "nh": 0.75, "sh": 0.6, "ghat": 0.5, "forest": 0.3}
BUSY_ENDS = {"bengaluru": 1.35, "mysuru": 1.1, "mangaluru": 1.15}


def typical_congestion(road: RoadInfo, moment: datetime) -> float:
    """0-100, from the usual shape of a day. It is a model, not a live measurement."""
    local = to_ist(moment)
    level = HOURLY[local.hour] * CLASS_LOAD[road.road_class]
    level *= max(BUSY_ENDS.get(road.start, 1), BUSY_ENDS.get(road.end, 1))
    if local.weekday() >= 5:
        level *= 0.85
    return min(100.0, level * 80)


def forecast(incident: TrafficIncident, rain_mm: float = 0) -> dict:
    now = to_ist(utcnow())
    return predict_recovery({
        "incident": incident.kind if incident.kind in INCIDENTS else "congestion", "severity": incident.severity,
        "lanes_total": incident.lanes_total, "lanes_blocked": incident.lanes_blocked, "queue_m": incident.queue_m,
        "inflow_vph": incident.inflow_vph, "outflow_vph": incident.outflow_vph, "speed_kmh": incident.speed_kmh,
        "hour": now.hour + now.minute / 60, "is_weekend": int(now.weekday() >= 5), "rain_mm": rain_mm})


def active_incidents(db: Session) -> list[TrafficIncident]:
    return list(db.scalars(select(TrafficIncident).where(TrafficIncident.status == "active")
                           .order_by(TrafficIncident.created_at.desc())))


def create(db: Session, actor: User | None, road_slug: str, chainage_m: float, is_simulated: bool = False,
           **fields) -> TrafficIncident:
    road = get_network(db).road(road_slug)
    chainage_m = min(max(chainage_m, 0), road.length_km * 1000)
    incident = TrafficIncident(road_id=road.id, chainage_m=chainage_m, geom=point(*road.line.at(chainage_m)),
                               is_simulated=is_simulated, status="active", created_at=utcnow(), **fields)
    db.add(incident)
    db.flush()
    audit.record(db, actor, "incident.create", f"incident:{incident.id}", kind=incident.kind, simulated=is_simulated)
    db.commit()
    hub.publish({"type": "changed", "what": "traffic"})
    return incident


def clear(db: Session, actor: User | None, incident_id: int) -> TrafficIncident:
    incident = db.get(TrafficIncident, incident_id)
    if incident is None:
        raise not_found("Incident")
    incident.status, incident.cleared_at = "cleared", utcnow()
    audit.record(db, actor, "incident.clear", f"incident:{incident.id}")
    db.commit()
    hub.publish({"type": "changed", "what": "traffic"})
    return incident


def alert_text(incident: TrafficIncident, road: RoadInfo) -> dict:
    f = forecast(incident)
    return say("traffic_incident", incident=INCIDENT[incident.kind], road=road.name, low=f["low_min"], high=f["high_min"])


def view(incident: TrafficIncident, road: RoadInfo) -> dict:
    lat, lon = lat_lon(incident.geom)
    return {"id": incident.id, "kind": incident.kind, "road": road.slug, "road_name": road.name,
            "km": round(incident.chainage_m / 1000, 1), "lat": lat, "lon": lon, "description": incident.description,
            "severity": incident.severity, "lanes_total": incident.lanes_total, "lanes_blocked": incident.lanes_blocked,
            "speed_kmh": round(incident.speed_kmh), "queue_m": round(incident.queue_m),
            "inflow_vph": round(incident.inflow_vph), "outflow_vph": round(incident.outflow_vph),
            "status": incident.status, "is_simulated": incident.is_simulated,
            "created_at": incident.created_at.isoformat(), "forecast": forecast(incident)}
