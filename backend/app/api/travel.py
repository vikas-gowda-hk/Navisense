"""Map data, GPS, route advisor, ghats, trip planner and sharing."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, Db, MaybeUser
from app.core.clock import to_ist, utcnow
from app.core.errors import AppError, not_found
from app.core.ratelimit import rate_limit
from app.core.security import new_secret_token
from app.models import Trip
from app.models.common import lat_lon, point
from app.repositories import trips, users
from app.schemas.requests import GpsFix, PlanRequest, RouteSearch, ShareTrip, TripLocation
from app.services import ghat, gps, planner
from app.services.intelligence import IntelligenceEngine
from app.services.live import live_fleet
from app.services.network import RoadInfo, get_network

router = APIRouter()


# ---- map -----------------------------------------------------------------------------------------

@router.get("/places", tags=["Map"])
def places(db: Db):
    return [{"slug": p.slug, "name": p.name, "lat": p.lat, "lon": p.lon, "selectable": p.selectable}
            for p in get_network(db).places.values()]


@router.get("/roads", tags=["Map"])
def roads(db: Db):
    return [{"slug": r.slug, "name": r.name, "road_class": r.road_class, "length_km": r.length_km, "coverage": r.coverage,
             "geometry_source": r.geometry_source, "ghat": r.ghat["slug"] if r.ghat else None,
             "forest": r.forest["slug"] if r.forest else None,
             "rules": [{"effect": x.effect, "vehicles": x.vehicles, "text": {"en": x.text_en, "kn": x.text_kn},
                        "source_name": x.source_name, "source_url": x.source_url, "verification": x.verification}
                       for x in r.rules],
             "line": r.line.part(0, r.length_km * 1000)[:: 6 if r.ghat else 1]} for r in get_network(db).roads.values()]


# ---- GPS -----------------------------------------------------------------------------------------

@router.post("/gps", tags=["GPS"], dependencies=[Depends(rate_limit("gps", 240, 60))])
def post_gps(body: GpsFix, user: CurrentUser, db: Db):
    """One GPS fix. Returns ghat advice for this vehicle when a bend is near."""
    vehicle = users.own_vehicle(db, user, body.vehicle_id)
    if vehicle is None:
        raise not_found("Vehicle")
    recorded = body.recorded_at if body.recorded_at.tzinfo else to_ist(body.recorded_at)
    advice = gps.ingest_from_user(db, user, vehicle, gps.Fix(body.lat, body.lon, body.speed_kmh, body.accuracy_m, recorded))
    live = live_fleet.get(vehicle.id)
    return {"advice": advice, "road": live.road, "direction": live.direction,
            "km": None if live.chainage_m is None else round(live.chainage_m / 1000, 2)}


@router.delete("/gps/{vehicle_id}", status_code=204, tags=["GPS"])
def stop_sharing(vehicle_id: int, user: CurrentUser, db: Db):
    if users.own_vehicle(db, user, vehicle_id) is None:
        raise not_found("Vehicle")
    live_fleet.remove(vehicle_id)
    gps.broadcast()


@router.get("/gps/live", tags=["GPS"])
def live(db: Db, user: MaybeUser):
    fleet = users.fleet_of(db, user) if user else None
    return [v.public() | {"mine": user is not None and v.owner_id == user.id}
            for v in live_fleet.visible_to(user.id if user else None, user.role_name if user and not user.is_demo else None,
                                           fleet.id if fleet else None)]


# ---- route advisor -------------------------------------------------------------------------------

@router.post("/routes/search", tags=["Route advisor"], dependencies=[Depends(rate_limit("routes", 60, 60))])
def search_routes(body: RouteSearch, db: Db):
    depart = to_ist(body.depart_at) if body.depart_at else to_ist(utcnow())
    return IntelligenceEngine(db).search(body.origin, body.destination, body.vehicle, depart, body.stops)


@router.get("/routes/risk-config", tags=["Route advisor"])
def risk_config(db: Db):
    return IntelligenceEngine(db).config


# ---- ghats ---------------------------------------------------------------------------------------

def _turns(road: RoadInfo) -> list[dict]:
    return [{"id": t.id, "km": round(t.chainage_m / 1000, 2), "chainage_m": t.chainage_m, "severity": t.severity,
             "warn_m": t.warn_m, "source": t.source, "lat": t.lat, "lon": t.lon} for t in road.turns]


@router.get("/ghats", tags=["Ghat intelligence"])
def ghats(db: Db):
    network, vehicles = get_network(db), live_fleet.all()
    out = []
    for road in (r for r in network.roads.values() if r.ghat):
        status = ghat.road_status(road, vehicles)
        out.append({"slug": road.ghat["slug"], "name": road.ghat["name"], "road": road.slug, "road_name": road.name,
                    "length_km": road.length_km, "geometry_source": road.geometry_source, "turns": len(road.turns),
                    "hairpins": sum(t.severity == "hairpin" for t in road.turns),
                    "from": network.places[road.start].name, "to": network.places[road.end].name,
                    "status": {k: v for k, v in status.items() if k != "segments"}})
    return out


@router.get("/ghats/offline-pack", tags=["Ghat intelligence"])
def offline_pack(db: Db):
    """Every marked bend, small enough to keep on the phone for places without signal."""
    return {"made_at": utcnow().isoformat(), "turns": [
        {"ghat": r.ghat["name"], "lat": round(t.lat, 5), "lon": round(t.lon, 5), "severity": t.severity, "warn_m": t.warn_m}
        for r in get_network(db).roads.values() if r.ghat for t in r.turns]}


@router.get("/ghats/{slug}", tags=["Ghat intelligence"])
def ghat_detail(slug: str, db: Db):
    network = get_network(db)
    road = network.ghat_road(slug)
    vehicles = live_fleet.on_road(road.slug)
    return {"slug": slug, "name": road.ghat["name"], "road": road.slug, "road_name": road.name, "length_km": road.length_km,
            "geometry_source": road.geometry_source, "from": network.places[road.start].name,
            "to": network.places[road.end].name, "line": road.line.part(0, road.length_km * 1000), "turns": _turns(road),
            "status": ghat.road_status(road, vehicles), "vehicles": [v.public() for v in vehicles]}


# ---- planner and trips ---------------------------------------------------------------------------

def _trip(t: Trip) -> dict:
    return {"id": t.id, "origin": t.origin, "destination": t.destination, "stops": t.stops, "vehicle": t.vehicle,
            "preference": t.preference, "depart_at": t.depart_at.isoformat(), "arrive_at": t.arrive_at.isoformat(),
            "status": t.status, "names": t.summary["names"], "km": t.summary["km"], "risk": t.summary["risk"],
            "sections": t.summary["sections"], "shared": bool(t.share_expires_at and t.share_expires_at > utcnow())}


@router.post("/planner/plan", tags=["Travel planner"], dependencies=[Depends(rate_limit("plan", 30, 60))])
def plan_trip(body: PlanRequest, db: Db, user: MaybeUser):
    depart = to_ist(body.depart_at)
    if depart < utcnow() - timedelta(hours=1):
        raise AppError("past_time", "Choose a departure time in the future.", 422)
    plan = planner.make_plan(db, body.origin, body.destination, body.vehicle, body.preference, depart, body.stops)
    plan["ai_summary"] = planner.ai_summary(plan, user.language if user else "en")
    return plan


@router.post("/trips", status_code=201, tags=["Travel planner"])
def save_trip(body: PlanRequest, db: Db, user: CurrentUser):
    """The server plans again instead of trusting numbers sent by the browser."""
    depart = to_ist(body.depart_at)
    plan = planner.make_plan(db, body.origin, body.destination, body.vehicle, body.preference, depart, body.stops)
    route = plan["route"]
    trip = Trip(user_id=user.id, origin=body.origin, destination=body.destination, stops=body.stops, vehicle=body.vehicle,
                preference=body.preference, depart_at=depart, arrive_at=datetime.fromisoformat(route["arrive_at"]),
                road_slugs=route["road_slugs"], status="planned",
                summary={"names": plan["names"], "km": route["km"], "risk": route["risk"], "sections": plan["sections"]})
    db.add(trip)
    db.commit()
    return _trip(trip)


@router.get("/trips", tags=["Travel planner"])
def my_trips(db: Db, user: CurrentUser):
    return [_trip(t) for t in trips.of_user(db, user)]


def _own_trip(db, user, trip_id: int) -> Trip:
    trip = trips.own(db, user, trip_id)
    if trip is None:
        raise not_found("Trip")
    return trip


NEXT_STATUS = {"start": ("planned", "active"), "complete": ("active", "completed"), "cancel": ("planned", "cancelled")}


@router.post("/trips/{trip_id}/{action}", tags=["Travel planner"],
             openapi_extra={"description": "action: start, complete or cancel"})
def change_trip(trip_id: int, action: str, db: Db, user: CurrentUser):
    trip = _own_trip(db, user, trip_id)
    if action not in NEXT_STATUS:
        raise not_found("Action")
    needed, new = NEXT_STATUS[action]
    if trip.status != needed:
        raise AppError("wrong_status", "This trip cannot be changed that way now.", 409)
    trip.status = new
    if new in ("completed", "cancelled"):
        trip.share_token_hash = trip.share_expires_at = trip.last_geom = None
    db.commit()
    return _trip(trip)


@router.delete("/trips/{trip_id}", status_code=204, tags=["Travel planner"])
def delete_trip(trip_id: int, db: Db, user: CurrentUser):
    db.delete(_own_trip(db, user, trip_id))
    db.commit()


@router.put("/trips/{trip_id}/share", tags=["Travel planner"])
def share_trip(trip_id: int, body: ShareTrip, db: Db, user: CurrentUser):
    """Makes a private link that stops working by itself. Making a new one cancels the old one."""
    trip = _own_trip(db, user, trip_id)
    token, trip.share_token_hash = new_secret_token()
    trip.share_expires_at = utcnow() + timedelta(hours=body.hours)
    db.commit()
    return {"token": token, "expires_at": trip.share_expires_at.isoformat()}


@router.delete("/trips/{trip_id}/share", status_code=204, tags=["Travel planner"])
def stop_trip_share(trip_id: int, db: Db, user: CurrentUser):
    trip = _own_trip(db, user, trip_id)
    trip.share_token_hash = trip.share_expires_at = trip.last_geom = None
    db.commit()


@router.put("/trips/{trip_id}/location", status_code=204, tags=["Travel planner"])
def update_trip_location(trip_id: int, body: TripLocation, db: Db, user: CurrentUser):
    trip = _own_trip(db, user, trip_id)
    if not trip.share_expires_at or trip.share_expires_at < utcnow():
        raise AppError("not_shared", "Share this trip first.", 409)
    trip.last_geom, trip.last_seen_at = point(body.lat, body.lon), utcnow()
    db.commit()


@router.get("/shared/{token}", tags=["Travel planner"])
def shared_trip(token: str, db: Db):
    trip = trips.by_share_token(db, token)
    if trip is None:
        raise AppError("share_expired", "This link is wrong or has expired.", 404)
    here = lat_lon(trip.last_geom)
    network = get_network(db)
    return {"names": trip.summary["names"], "vehicle": trip.vehicle, "status": trip.status,
            "depart_at": trip.depart_at.isoformat(), "arrive_at": trip.arrive_at.isoformat(),
            "lines": [network.roads[s].line.part(0, network.roads[s].length_km * 1000) for s in trip.road_slugs
                      if s in network.roads],
            "lat": here[0] if here else None, "lon": here[1] if here else None,
            "last_seen_at": trip.last_seen_at.isoformat() if trip.last_seen_at else None}
