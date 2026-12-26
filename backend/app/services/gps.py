"""One pipeline for every GPS fix. Real phones and the simulator both use it, so a
demonstration tests exactly the code that real vehicles would use."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import User, VehiclePosition
from app.models.common import point
from app.services import ghat, traffic, wildlife
from app.services.intelligence import IntelligenceEngine
from app.services.live import LiveVehicle, live_fleet
from app.services.network import RoadNetwork, get_network
from app.services.notifications import notify
from app.services.realtime import hub

SAVE_EVERY_S = 30     # positions are thinned before they are stored
ON_ROAD_M = 120       # further than this from every known road: "off the network"
WILDLIFE_AHEAD_M, INCIDENT_AHEAD_M = 6000, 10_000
_last_saved: dict[int, datetime] = {}


@dataclass
class Fix:
    lat: float
    lon: float
    speed_kmh: float
    accuracy_m: float
    recorded_at: datetime


def locate(network: RoadNetwork, vehicle: LiveVehicle, previous: LiveVehicle | None) -> None:
    """Finds the road, the chainage and the direction."""
    if previous and previous.road:
        road = network.roads[previous.road]
        reach = 150 + max(vehicle.speed_kmh, 20) / 3.6 * max(1, (vehicle.updated_at - previous.updated_at).total_seconds()) * 2
        chainage, off = road.line.locate(vehicle.lat, vehicle.lon, near_m=previous.chainage_m, window_m=reach)
        at_end = chainage < 40 or chainage > road.length_km * 1000 - 40
        if off <= ON_ROAD_M and not at_end:
            vehicle.road, vehicle.chainage_m = road.slug, chainage
            vehicle.trail = [*previous.trail, chainage][-4:]
            vehicle.direction = ghat.direction_from_trail(vehicle.trail, previous.direction)
    if vehicle.road is None:
        near = network.nearest_road(vehicle.lat, vehicle.lon, ON_ROAD_M)
        if near:
            vehicle.road, vehicle.chainage_m = near[0].slug, near[1]
            same = previous is not None and previous.road == vehicle.road
            vehicle.trail = [*previous.trail, near[1]][-4:] if same else [near[1]]
            vehicle.direction = ghat.direction_from_trail(vehicle.trail, previous.direction if same else 0)
    vehicle.in_ghat = vehicle.road is not None and network.roads[vehicle.road].ghat is not None


def ingest(db: Session, vehicle: LiveVehicle) -> dict | None:
    """Stores the fix and returns ghat advice for this vehicle, if a bend is near."""
    network = get_network(db)
    previous = live_fleet.get(vehicle.vehicle_id)
    locate(network, vehicle, previous)
    live_fleet.put(vehicle)
    if not vehicle.is_simulated:
        _save(db, vehicle, network)
    if vehicle.road is None:
        return None
    road = network.roads[vehicle.road]
    advice = ghat.evaluate(vehicle, live_fleet.on_road(road.slug), road) if vehicle.in_ghat else None
    if vehicle.owner_id and not vehicle.is_simulated:
        _alert_owner(db, vehicle, advice)
    return advice.dict() if advice else None


def ingest_from_user(db: Session, user: User, vehicle_row, fix: Fix) -> dict | None:
    if not user.gps_opt_in:
        raise AppError("gps_off", "Turn on GPS sharing in your privacy settings first.", 403)
    now = utcnow()
    if not now - timedelta(minutes=5) <= fix.recorded_at <= now + timedelta(seconds=30):
        raise AppError("bad_time", "The GPS time is too old. Check the clock on your phone.", 422)
    advice = ingest(db, LiveVehicle(
        vehicle_id=vehicle_row.id, pseudonym=vehicle_row.pseudonym, category=vehicle_row.category, lat=fix.lat, lon=fix.lon,
        speed_kmh=fix.speed_kmh, accuracy_m=fix.accuracy_m, updated_at=min(fix.recorded_at, now), owner_id=user.id,
        fleet_id=vehicle_row.fleet_id, label=vehicle_row.label))
    broadcast()
    return advice


def broadcast(advice: dict | None = None) -> None:
    """Sends only the vehicles that everybody is allowed to see."""
    hub.publish({"type": "vehicles", "vehicles": [v.public() for v in live_fleet.visible_to(None, None)],
                 "advice": advice or {}})


def _save(db: Session, v: LiveVehicle, network: RoadNetwork) -> None:
    last = _last_saved.get(v.vehicle_id)
    if last and (v.updated_at - last).total_seconds() < SAVE_EVERY_S:
        return
    _last_saved[v.vehicle_id] = v.updated_at
    db.add(VehiclePosition(vehicle_id=v.vehicle_id, geom=point(v.lat, v.lon), speed_kmh=v.speed_kmh, accuracy_m=v.accuracy_m,
                           road_id=network.roads[v.road].id if v.road else None, chainage_m=v.chainage_m,
                           direction=v.direction, recorded_at=v.updated_at))
    db.commit()


def _alert_owner(db: Session, v: LiveVehicle, advice: ghat.Advice | None) -> None:
    owner = db.get(User, v.owner_id)
    if advice:
        simulated = bool(advice.opposing and advice.opposing["is_simulated"])
        notify(db, owner, "ghat", advice.severity, advice.text, f"ghat:{advice.turn.id}:{advice.state}", 3, simulated)
    engine = IntelligenceEngine(db)
    road = engine.network.roads[v.road]
    hazards = engine.hazards.get(road.id)
    if hazards is None:
        return

    def is_ahead(chainage: float, reach: float) -> bool:
        gap = chainage - v.chainage_m
        return abs(gap) <= reach and (v.direction == 0 or gap * v.direction > -200)
    for report, species in hazards.wildlife:
        trusted = report.status == "verified" or report.confidence >= wildlife.ALERT_CONFIDENCE
        if trusted and is_ahead(report.chainage_m, WILDLIFE_AHEAD_M):
            notify(db, owner, "wildlife", "critical" if report.status == "verified" else "caution",
                   wildlife.alert_text(report, species, road), f"wildlife:{report.id}:{report.status}", 60, report.is_simulated)
    for incident in hazards.incidents:
        if is_ahead(incident.chainage_m, INCIDENT_AHEAD_M):
            notify(db, owner, "accident" if incident.kind == "accident" else "traffic", "warning",
                   traffic.alert_text(incident, road), f"incident:{incident.id}", 30, incident.is_simulated)


def delete_old_positions(db: Session) -> None:
    db.execute(delete(VehiclePosition).where(
        VehiclePosition.recorded_at < utcnow() - timedelta(hours=get_settings().gps_retention_hours)))
    db.commit()
