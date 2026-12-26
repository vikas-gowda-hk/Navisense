"""Fills the database with Karnataka sample data.  Run:  python -m database.seed_db

Safe to run again: roads and rules are refreshed, user accounts are kept.
"""
import argparse
import json
import os
import sys
from datetime import date, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.core.config import get_settings  # noqa: E402
from app.core.db import session_scope  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    AppSetting,
    BlindTurn,
    EmergencyContact,
    FleetOperator,
    ForestZone,
    GhatZone,
    Place,
    Road,
    RoadRule,
    RoadSegment,
    Role,
    User,
    Vehicle,
    WildlifeSpecies,
)
from app.models.common import ROLES, point  # noqa: E402
from app.services.geo import RoadLine, find_blind_turns, smooth  # noqa: E402
from app.services.risk import DEFAULT_RISK_CONFIG  # noqa: E402
from sqlalchemy import delete, select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from database.sample_geometry import ghat_line  # noqa: E402

SEED = ROOT / "database" / "seed"
SEGMENT_M = {"ghat": 1000, "forest": 5000}

SPECIES = [  # code, English, Kannada, sensitive, minutes a sighting stays relevant, risk 0-100
    ("elephant", "Elephant", "ಆನೆ", False, 180, 95), ("tiger", "Tiger", "ಹುಲಿ", True, 90, 90),
    ("leopard", "Leopard", "ಚಿರತೆ", True, 90, 80), ("wild_boar", "Wild boar", "ಕಾಡು ಹಂದಿ", False, 60, 65),
    ("deer", "Deer", "ಜಿಂಕೆ", False, 60, 60), ("gaur", "Gaur (Indian bison)", "ಕಾಡೆಮ್ಮೆ", False, 120, 85),
    ("other", "Other wild animal", "ಇತರ ಕಾಡುಪ್ರಾಣಿ", False, 60, 55),
]
DEMO_USERS = [  # only created when DEMO_MODE is on
    ("Asha (demo traveller)", "traveller@navisense.demo", "traveller"),
    ("Ravi (demo contributor)", "contributor@navisense.demo", "vehicle_contributor"),
    ("Meera (demo reporter)", "reporter@navisense.demo", "verified_reporter"),
    ("Demo Fleet", "fleet@navisense.demo", "fleet_operator"),
    ("Demo Administrator", "admin@navisense.demo", "administrator"),
]
DEMO_PASSWORD = "Navisense@123"


def upsert(db: Session, model, key: str, value, **fields):
    row = db.scalar(select(model).where(getattr(model, key) == value))
    if row is None:
        row = model(**{key: value})
        db.add(row)
    for name, field in fields.items():
        setattr(row, name, field)
    return row


def seed_roads(db: Session) -> None:
    data = json.loads((SEED / "network.json").read_text(encoding="utf-8"))
    real_file = SEED / "road_geometry_osm.json"
    # Tests always use the sample shapes, so that they do not depend on a download.
    use_real = real_file.exists() and not os.environ.get("NAVISENSE_SAMPLE_ROADS")
    real = json.loads(real_file.read_text(encoding="utf-8")) if use_real else {}

    places, coords = {}, {}
    for slug, en, kn, lat, lon, selectable in data["places"]:
        places[slug] = upsert(db, Place, "slug", slug, name_en=en, name_kn=kn, geom=point(lat, lon),
                              selectable=bool(selectable))
        coords[slug] = (lat, lon)
    ghats = {s: upsert(db, GhatZone, "slug", s, name_en=en, name_kn=kn) for s, en, kn in data["ghats"]}
    forests = {s: upsert(db, ForestZone, "slug", s, name_en=en, name_kn=kn, base_risk=risk)
               for s, en, kn, risk in data["forests"]}
    db.flush()

    roads = {}
    for r in data["roads"]:
        a, b, length, source = coords[r["a"]], coords[r["b"]], r["km"], "sample"
        if r["id"] in real:
            line, length, source = real[r["id"]]["coordinates"], real[r["id"]]["km"], "osm"
        elif r["cls"] == "ghat":
            line = ghat_line(a, b, length, r["id"])
        else:
            line = smooth([a, *map(tuple, r.get("via", [])), b])
        road = roads[r["id"]] = upsert(
            db, Road, "slug", r["id"], name=r["name"], start_id=places[r["a"]].id, end_id=places[r["b"]].id,
            road_class=r["cls"], length_km=length, coverage=r.get("coverage", "full"), geometry_source=source,
            ghat_id=ghats[r["ghat"]].id if "ghat" in r else None,
            forest_id=forests[r["forest"]].id if "forest" in r else None,
            geom="SRID=4326;LINESTRING(" + ",".join(f"{lon} {lat}" for lon, lat in line) + ")")
        db.flush()

        db.execute(delete(RoadSegment).where(RoadSegment.road_id == road.id))
        size, total = SEGMENT_M.get(r["cls"], 10_000), length * 1000
        count = max(1, round(total / size))
        for i in range(count):
            db.add(RoadSegment(road_id=road.id, seq=i, from_m=total * i / count, to_m=total * (i + 1) / count))

        if r["cls"] == "ghat":  # keep the bends that an administrator placed by hand
            db.execute(delete(BlindTurn).where(BlindTurn.road_id == road.id, BlindTurn.source == "detected"))
            shape = RoadLine(line, length)
            for turn in find_blind_turns(shape):
                db.add(BlindTurn(road_id=road.id, chainage_m=turn["chainage_m"], severity=turn["severity"],
                                 warn_m=250 if turn["severity"] == "hairpin" else 200,
                                 geom=point(*shape.at(turn["chainage_m"]))))

    if not db.scalar(select(RoadRule.id).limit(1)):
        for rule in json.loads((SEED / "rules.json").read_text(encoding="utf-8")):
            for slug in rule.get("roads", [rule.get("road")]):
                db.add(RoadRule(
                    road_id=roads[slug].id, code=rule["code"], vehicles=rule["vehicles"], effect=rule["effect"],
                    start_time=time.fromisoformat(rule["start"]) if "start" in rule else None,
                    end_time=time.fromisoformat(rule["end"]) if "end" in rule else None, months=rule.get("months"),
                    text_en=rule["text_en"], text_kn=rule["text_kn"], source_name=rule["source_name"],
                    source_url=rule["source_url"], verification=rule["verification"],
                    source_date=date.fromisoformat(rule["source_date"]) if rule["source_date"] else None))


def seed_people(db: Session) -> None:
    roles = {name: upsert(db, Role, "name", name) for name in ROLES}
    db.flush()
    if not get_settings().demo_mode:
        return
    hashed = hash_password(DEMO_PASSWORD)
    users = {}
    for name, email, role in DEMO_USERS:
        users[role] = upsert(db, User, "email", email, name=name, role_id=roles[role].id, password_hash=hashed,
                             is_demo=True, is_active=True)
    db.flush()
    fleet = upsert(db, FleetOperator, "user_id", users["fleet_operator"].id, company="Sahyadri Demo Travels")
    db.flush()
    owner = users["fleet_operator"].id
    for label, category, pseudonym in [("Bus 1", "bus", "BUS-D101"), ("Bus 2", "bus", "BUS-D102"),
                                       ("Truck 1", "truck", "TRK-D201")]:
        upsert(db, Vehicle, "pseudonym", pseudonym, owner_id=owner, fleet_id=fleet.id, label=label, category=category)
    upsert(db, Vehicle, "pseudonym", "MOT-D301", owner_id=users["vehicle_contributor"].id, label="My bike",
           category="motorcycle")
    upsert(db, EmergencyContact, "email", "family@example.com", user_id=users["traveller"].id,
           name="Demo family contact", relation="Family", phone=None)


def create_admin(db: Session, email: str, password: str) -> None:
    role = db.scalar(select(Role).where(Role.name == "administrator"))
    upsert(db, User, "email", email.lower(), name="Administrator", role_id=role.id,
           password_hash=hash_password(password), is_active=True)


def run(db: Session) -> None:
    db.execute(text("SELECT postgis_version()"))  # fail early with a clear message if PostGIS is missing
    seed_people(db)
    seed_roads(db)
    for code, en, kn, sensitive, ttl, risk in SPECIES:
        if not db.scalar(select(WildlifeSpecies.id).where(WildlifeSpecies.code == code)):
            db.add(WildlifeSpecies(code=code, name_en=en, name_kn=kn, is_sensitive=sensitive, ttl_minutes=ttl, risk=risk))
    if db.get(AppSetting, "risk") is None:
        db.add(AppSetting(key="risk", value=DEFAULT_RISK_CONFIG))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-email")
    parser.add_argument("--admin-password")
    args = parser.parse_args()
    with session_scope() as session:
        run(session)
        if args.admin_email and args.admin_password:
            create_admin(session, args.admin_email, args.admin_password)
    print("Database is ready.")
