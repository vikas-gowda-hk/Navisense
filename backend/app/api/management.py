"""Administrator, fleet and simulation endpoints."""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, func, select

from app.api.deps import Admin, Db, FleetUser, ProtectedSettings, RealAccount, allow
from app.core.clock import utcnow
from app.core.errors import AppError, not_found
from app.models import (
    AppSetting,
    AuditLog,
    BlindTurn,
    CommunityReport,
    EmergencyEvent,
    FleetOperator,
    RoadRule,
    RoadSegment,
    Trip,
    User,
    Vehicle,
    VerificationRecord,
    WildlifeReport,
    WildlifeSpecies,
)
from app.models.common import lat_lon, point
from app.repositories import users
from app.schemas.requests import (
    IncidentIn,
    ReviewReport,
    ReviewWildlife,
    RiskConfig,
    RuleUpdate,
    SegmentSize,
    SetActive,
    SetRole,
    SimIncident,
    SimSpeed,
    SimStart,
    SimVehicleChange,
    SimVehicleIn,
    SimWeather,
    SimWildlife,
    SpeciesUpdate,
    TurnIn,
    TurnUpdate,
)
from app.services import announce, audit, community, emergency, traffic, wildlife
from app.services.live import STALE_S, live_fleet
from app.services.network import get_network, reload_network
from simulation.engine import simulator
from simulation.scenarios import SCENARIOS

admin = APIRouter(prefix="/admin", tags=["Administration"], dependencies=[Depends(allow("administrator"))])
fleet = APIRouter(prefix="/fleet", tags=["Fleet"])
simulation = APIRouter(prefix="/simulation", tags=["Simulation"], dependencies=[Depends(allow("administrator"))])


def _name_for(actor: User, user: User | None) -> str | None:
    """The shared demo administrator never sees the names of real people."""
    if user is None:
        return None
    return user.name if user.is_demo or not actor.is_demo else "(hidden in the demo)"


# ---- overview --------------------------------------------------------------------------------------

@admin.get("/overview")
def overview(db: Db):
    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where))
    since = utcnow() - timedelta(days=13)
    per_day = {}
    for model, key in ((WildlifeReport, "wildlife"), (CommunityReport, "road")):
        day = func.date(func.timezone("Asia/Kolkata", model.created_at))
        for d, n in db.execute(select(day, func.count()).where(model.created_at > since).group_by(day)):
            per_day.setdefault(d.isoformat(), {"wildlife": 0, "road": 0})[key] = n
    days = [(utcnow() + timedelta(hours=5.5) - timedelta(days=i)).date().isoformat() for i in range(13, -1, -1)]
    return {
        "users": count(User), "vehicles": count(Vehicle), "live_vehicles": len(live_fleet.all()),
        "trips": count(Trip), "wildlife_waiting": count(WildlifeReport, WildlifeReport.status.in_(("unverified", "under_review")),
                                                        WildlifeReport.expires_at > utcnow()),
        "reports_waiting": count(CommunityReport, CommunityReport.status == "pending", CommunityReport.expires_at > utcnow()),
        "active_incidents": len(traffic.active_incidents(db)),
        "active_emergencies": count(EmergencyEvent, EmergencyEvent.status == "active"),
        "reports_per_day": [{"day": d, **per_day.get(d, {"wildlife": 0, "road": 0})} for d in days],
        "by_category": [{"category": c, "count": n} for c, n in db.execute(
            select(CommunityReport.category, func.count()).group_by(CommunityReport.category).order_by(func.count().desc()))]}


@admin.get("/audit")
def audit_log(actor: Admin, db: Db, limit: Annotated[int, Query(ge=1, le=200)] = 100):
    rows = db.execute(select(AuditLog, User).outerjoin(User, User.id == AuditLog.actor_id)
                      .order_by(AuditLog.id.desc()).limit(limit)).unique()
    return [{"id": a.id, "at": a.created_at.isoformat(), "who": _name_for(actor, who), "action": a.action, "target": a.target,
             "detail": a.detail} for a, who in rows]


# ---- users ------------------------------------------------------------------------------------------

@admin.get("/users")
def list_users(actor: Admin, db: Db, q: Annotated[str, Query(max_length=80)] = "", limit: Annotated[int, Query(ge=1, le=100)] = 50,
               offset: Annotated[int, Query(ge=0)] = 0):
    rows, total = users.search(db, q, limit, offset, demo_only=actor.is_demo)
    return {"total": total, "items": [{"id": u.id, "name": u.name, "email": u.email, "role": u.role_name,
                                       "is_active": u.is_active, "is_demo": u.is_demo,
                                       "created_at": u.created_at.isoformat()} for u in rows]}


def _editable_user(db, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise not_found("User")
    return user


@admin.put("/users/{user_id}/role", status_code=204, dependencies=[RealAccount])
def set_role(user_id: int, body: SetRole, actor: Admin, db: Db):
    user = _editable_user(db, user_id)
    if user.role_name == "administrator" and body.role != "administrator" and users.count_admins(db) <= 1:
        raise AppError("last_admin", "The last administrator must keep this role.", 409)
    before = user.role_name
    user.role = users.role(db, body.role)
    if body.role == "fleet_operator" and users.fleet_of(db, user) is None:
        db.add(FleetOperator(user_id=user.id, company=body.company or user.name))
    audit.record(db, actor, "user.role", f"user:{user.id}", before=before, after=body.role)
    db.commit()


@admin.put("/users/{user_id}/active", status_code=204, dependencies=[RealAccount])
def set_active(user_id: int, body: SetActive, actor: Admin, db: Db):
    user = _editable_user(db, user_id)
    if user.id == actor.id:
        raise AppError("own_account", "You cannot disable your own account.", 409)
    user.is_active = body.is_active
    audit.record(db, actor, "user.active", f"user:{user.id}", active=body.is_active)
    db.commit()


# ---- reviews ------------------------------------------------------------------------------------------

@admin.get("/wildlife")
def wildlife_queue(actor: Admin, db: Db, view: str = "waiting"):
    query = select(WildlifeReport, WildlifeSpecies).join(WildlifeSpecies)
    if view == "waiting":
        query = query.where(WildlifeReport.status.in_(("unverified", "under_review")), WildlifeReport.expires_at > utcnow())
    roads = get_network(db).by_id
    return [wildlife.admin_view(r, s, roads.get(r.road_id), exact=r.is_simulated or not actor.is_demo)
            for r, s in db.execute(query.order_by(WildlifeReport.created_at.desc()).limit(100))]


@admin.post("/wildlife/{report_id}/review")
def review_wildlife(report_id: int, body: ReviewWildlife, actor: Admin, db: Db):
    report = wildlife.set_status(db, actor, report_id, body.status, body.note, body.expires_in_minutes)
    told = announce.new_wildlife(db, report) if body.status == "verified" else 0
    return {"status": report.status, "expires_at": report.expires_at.isoformat(), "travellers_notified": told}


@admin.put("/wildlife/species/{code}", status_code=204, dependencies=[ProtectedSettings])
def edit_species(code: str, body: SpeciesUpdate, actor: Admin, db: Db):
    row = db.scalar(select(WildlifeSpecies).where(WildlifeSpecies.code == code))
    if row is None:
        raise not_found("Animal type")
    changes = body.model_dump(exclude_none=True)
    for name, value in changes.items():
        setattr(row, name, value)
    audit.record(db, actor, "species.edit", code, **changes)
    db.commit()


@admin.get("/reports")
def report_queue(actor: Admin, db: Db, view: str = "waiting"):
    query = select(CommunityReport, User).outerjoin(User, User.id == CommunityReport.reporter_id)
    if view == "waiting":
        query = query.where(CommunityReport.status == "pending", CommunityReport.expires_at > utcnow())
    roads = get_network(db).by_id
    return [community.view(r, roads.get(r.road_id)) | {"reporter": _name_for(actor, who)}
            for r, who in db.execute(query.order_by(CommunityReport.created_at.desc()).limit(100)).unique()]


@admin.post("/reports/{report_id}/review")
def review_report(report_id: int, body: ReviewReport, actor: Admin, db: Db):
    report = community.review(db, actor, report_id, body.status, body.note, body.expires_in_hours)
    told = announce.approved_report(db, report) if body.status == "approved" else 0
    return {"status": report.status, "expires_at": report.expires_at.isoformat(), "travellers_notified": told}


@admin.get("/reviews")
def review_history(actor: Admin, db: Db):
    rows = db.execute(select(VerificationRecord, User).outerjoin(User, User.id == VerificationRecord.admin_id)
                      .order_by(VerificationRecord.id.desc()).limit(100)).unique()
    return [{"type": v.report_type, "report_id": v.report_id, "from": v.from_status, "to": v.to_status, "note": v.note,
             "by": _name_for(actor, who), "at": v.created_at.isoformat()} for v, who in rows]


@admin.get("/emergencies")
def emergencies(actor: Admin, db: Db):
    query = select(EmergencyEvent, User.name).join(User, User.id == EmergencyEvent.user_id)
    if actor.is_demo:
        query = query.where(User.is_demo)  # a real person's emergency is never shown to demo visitors
    rows = db.execute(query.order_by(EmergencyEvent.created_at.desc()).limit(50))
    return [emergency.view(e) | {"user": name} for e, name in rows]


# ---- traffic incidents ---------------------------------------------------------------------------------

@admin.post("/incidents", status_code=201)
def add_incident(body: IncidentIn, actor: Admin, db: Db):
    fields = body.model_dump(exclude={"road", "km"})
    incident = traffic.create(db, actor, body.road, body.km * 1000, **fields)
    announce.new_incident(db, incident)
    return traffic.view(incident, get_network(db).by_id[incident.road_id])


@admin.post("/incidents/{incident_id}/clear", status_code=204)
def clear_incident(incident_id: int, actor: Admin, db: Db):
    traffic.clear(db, actor, incident_id)


# ---- roads: bends, segments, rules, risk ------------------------------------------------------------------

@admin.get("/ghats/{slug}/turns")
def all_turns(slug: str, db: Db):
    road = get_network(db).ghat_road(slug)
    return [{"id": t.id, "chainage_m": t.chainage_m, "severity": t.severity, "warn_m": t.warn_m, "source": t.source,
             "is_active": t.is_active, "lat": lat_lon(t.geom)[0], "lon": lat_lon(t.geom)[1]}
            for t in db.scalars(select(BlindTurn).where(BlindTurn.road_id == road.id).order_by(BlindTurn.chainage_m))]


@admin.post("/ghats/{slug}/turns", status_code=201, dependencies=[ProtectedSettings])
def add_turn(slug: str, body: TurnIn, actor: Admin, db: Db):
    road = get_network(db).ghat_road(slug)
    if body.chainage_m > road.length_km * 1000:
        raise AppError("outside_road", f"This ghat is {road.length_km:g} km long.", 422)
    turn = BlindTurn(road_id=road.id, source="admin", geom=point(*road.line.at(body.chainage_m)), **body.model_dump())
    db.add(turn)
    db.flush()
    audit.record(db, actor, "turn.add", f"turn:{turn.id}", ghat=slug)
    db.commit()
    reload_network()
    return {"id": turn.id}


@admin.patch("/turns/{turn_id}", status_code=204, dependencies=[ProtectedSettings])
def edit_turn(turn_id: int, body: TurnUpdate, actor: Admin, db: Db):
    turn = db.get(BlindTurn, turn_id)
    if turn is None:
        raise not_found("Bend")
    changes = body.model_dump(exclude_none=True)
    for name, value in changes.items():
        setattr(turn, name, value)
    if "severity" in changes or "warn_m" in changes:
        turn.source = "admin"  # keeps the correction when the database is seeded again
    audit.record(db, actor, "turn.edit", f"turn:{turn.id}", **changes)
    db.commit()
    reload_network()


@admin.put("/ghats/{slug}/segments", status_code=200, dependencies=[ProtectedSettings])
def set_segments(slug: str, body: SegmentSize, actor: Admin, db: Db):
    road = get_network(db).ghat_road(slug)
    total = road.length_km * 1000
    count = max(1, round(total / body.size_m))
    db.execute(delete(RoadSegment).where(RoadSegment.road_id == road.id))
    db.add_all(RoadSegment(road_id=road.id, seq=i, from_m=total * i / count, to_m=total * (i + 1) / count) for i in range(count))
    audit.record(db, actor, "segments.resize", road.slug, size_m=body.size_m)
    db.commit()
    reload_network()
    return {"segments": count}


@admin.get("/rules")
def rules(db: Db):
    names = {r.id: r.name for r in get_network(db).roads.values()}
    return [{"id": r.id, "road": names[r.road_id], "code": r.code, "vehicles": r.vehicles, "effect": r.effect,
             "start_time": r.start_time.strftime("%H:%M") if r.start_time else None,
             "end_time": r.end_time.strftime("%H:%M") if r.end_time else None, "months": r.months,
             "text": {"en": r.text_en, "kn": r.text_kn}, "source_name": r.source_name, "source_url": r.source_url,
             "source_date": r.source_date.isoformat() if r.source_date else None, "verification": r.verification,
             "last_checked": r.last_checked.isoformat() if r.last_checked else None, "is_active": r.is_active}
            for r in db.scalars(select(RoadRule).order_by(RoadRule.id))]


@admin.patch("/rules/{rule_id}", status_code=204, dependencies=[ProtectedSettings])
def edit_rule(rule_id: int, body: RuleUpdate, actor: Admin, db: Db):
    rule = db.get(RoadRule, rule_id)
    if rule is None:
        raise not_found("Rule")
    changes = body.model_dump(exclude_none=True, exclude={"checked_now"})
    for name, value in changes.items():
        setattr(rule, name, value)
    if body.checked_now:
        rule.last_checked = utcnow()
    audit.record(db, actor, "rule.edit", f"rule:{rule.id}", **{k: str(v) for k, v in changes.items()})
    db.commit()
    reload_network()


@admin.put("/risk-config", dependencies=[ProtectedSettings])
def set_risk_config(body: RiskConfig, actor: Admin, db: Db):
    row = db.get(AppSetting, "risk") or AppSetting(key="risk")
    row.value = body.model_dump()
    db.add(row)
    audit.record(db, actor, "risk.config", "risk", **row.value)
    db.commit()
    return row.value


# ---- fleet ----------------------------------------------------------------------------------------------

@fleet.get("/overview")
def fleet_overview(user: FleetUser, db: Db):
    operator = users.fleet_of(db, user)
    if operator is None:
        raise not_found("Fleet")
    roads, rows = get_network(db).roads, []
    for v in db.scalars(select(Vehicle).where(Vehicle.fleet_id == operator.id).order_by(Vehicle.id)):
        live = live_fleet.get(v.id)
        online = live is not None and live.age_s() <= STALE_S
        rows.append({"id": v.id, "label": v.label, "category": v.category, "pseudonym": v.pseudonym, "online": online,
                     "speed_kmh": round(live.speed_kmh) if online else None,
                     "road_name": roads[live.road].name if online and live.road else None, "in_ghat": online and live.in_ghat,
                     "lat": live.lat if online else None, "lon": live.lon if online else None,
                     "age_s": round(live.age_s()) if live else None})
    return {"company": operator.company, "gps_opt_in": user.gps_opt_in, "vehicles": rows,
            "online": sum(r["online"] for r in rows), "in_ghat": sum(r["in_ghat"] for r in rows)}


# ---- simulation --------------------------------------------------------------------------------------------

def _state() -> dict:
    return simulator.state() | {"scenarios": [{"code": s.code, "name": s.name, "description": s.description, "road": s.road}
                                              for s in SCENARIOS.values()]}


@simulation.get("")
def sim_state():
    return _state()


@simulation.post("/start")
def sim_start(body: SimStart, actor: Admin, db: Db):
    simulator.start(db, body.scenario)
    audit.record(db, actor, "simulation.start", body.scenario)
    db.commit()
    return _state()


@simulation.post("/pause")
def sim_pause():
    simulator.pause()
    return _state()


@simulation.post("/resume")
def sim_resume():
    simulator.resume()
    return _state()


@simulation.post("/stop")
def sim_stop(actor: Admin, db: Db):
    simulator.stop(db)
    audit.record(db, actor, "simulation.stop")
    db.commit()
    return _state()


@simulation.put("/speed")
def sim_speed(body: SimSpeed):
    simulator.time_scale = body.time_scale
    simulator.touch()
    return _state()


@simulation.post("/vehicles", status_code=201)
def sim_add_vehicle(body: SimVehicleIn, db: Db):
    simulator.add_vehicle(db, body.category, body.road, body.km * 1000, body.direction, body.speed_kmh)
    simulator.touch()
    return _state()


@simulation.patch("/vehicles/{pseudonym}")
def sim_change_vehicle(pseudonym: str, body: SimVehicleChange):
    simulator.change_vehicle(pseudonym, body.speed_kmh, body.reverse)
    return _state()


@simulation.post("/wildlife", status_code=201)
def sim_wildlife(body: SimWildlife, db: Db):
    report = simulator.trigger_wildlife(db, body.species, body.road, body.km * 1000,
                                        "administrator" if body.verified else "traveller")
    simulator.touch()
    return {"id": report.id}


@simulation.post("/incident", status_code=201)
def sim_incident(body: SimIncident, db: Db):
    lanes = 3 if get_network(db).road(body.road).road_class == "expressway" else 2
    incident = simulator.trigger_incident(db, body.road, body.km * 1000, kind=body.kind, severity=body.severity,
                                          lanes_total=lanes, lanes_blocked=lanes - 1, inflow_vph=700 * lanes,
                                          outflow_vph=420 * lanes, queue_m=250, speed_kmh=12)
    simulator.touch()
    return {"id": incident.id}


@simulation.post("/incident/clear", status_code=204)
def sim_clear_incident(db: Db):
    simulator.clear_incident(db)


@simulation.post("/weather", status_code=204)
def sim_weather(body: SimWeather, db: Db):
    simulator.trigger_weather(db, body.road, body.kind)
    simulator.touch()
