"""Tests use their own database (navisense_test) and never call the internet."""
import os

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql://navisense:navisense@localhost:5433/navisense_test")
os.environ |= {"WEATHER_PROVIDER": "sample", "DEMO_MODE": "true", "SMTP_HOST": "", "LLM_API_KEY": "", "ENVIRONMENT": "test", "NAVISENSE_SAMPLE_ROADS": "1",
               "SECRET_KEY": "test-secret-that-is-long-enough-for-hs256"}

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from app import ROOT  # noqa: E402
from app.core import ratelimit  # noqa: E402
from app.core.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.live import live_fleet  # noqa: E402
from app.services.network import get_network, reload_network  # noqa: E402
from app.services.weather import weather_service  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from database import seed_db  # noqa: E402
from simulation.engine import simulator  # noqa: E402

PASSWORD = "Testing123"


@pytest.fixture(scope="session", autouse=True)
def database():
    if not engine.url.database.endswith("_test"):
        pytest.exit("Refusing to run: the test database name must end with _test")
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config(str(ROOT / "backend" / "alembic.ini")), "head")
    with SessionLocal() as db:
        seed_db.run(db)
        db.commit()
    yield


@pytest.fixture(autouse=True)
def clean_state():
    yield
    simulator.time_scale = 1.0
    with SessionLocal() as db:
        simulator.stop(db)
        for table in ("wildlife_reports", "community_reports", "traffic_incidents", "notifications", "trips",
                      "emergency_events", "vehicle_positions"):
            db.execute(text(f"DELETE FROM {table}"))
        db.commit()
    for v in live_fleet.all():
        live_fleet.remove(v.vehicle_id)
    weather_service.overrides.clear()
    ratelimit.reset()
    reload_network()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def network(db):
    return get_network(db)


@pytest.fixture
def client():
    return TestClient(app)  # without "with": background jobs stay off, tests drive the simulator by hand


@pytest.fixture
def login(client):
    def as_role(role: str) -> dict:
        emails = {"traveller": "traveller", "contributor": "contributor", "reporter": "reporter", "fleet": "fleet", "admin": "admin"}
        response = client.post("/api/auth/login", json={"email": f"{emails[role]}@navisense.demo", "password": seed_db.DEMO_PASSWORD})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['token']}"}
    return as_role


@pytest.fixture
def new_user(client):
    """Registers a fresh account. Returns (headers, user)."""
    counter = iter(range(1000))

    def make(name="Test User", **extra):
        import uuid
        email = f"user{next(counter)}-{uuid.uuid4().hex[:8]}@example.com"
        r = client.post("/api/auth/register", json={"name": name, "email": email, "password": PASSWORD, **extra})
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]
    return make


@pytest.fixture
def real_admin(new_user, db):
    """An administrator that is not a shared demo account."""
    from app.models import User
    from app.repositories import users
    headers, me = new_user("Real Admin")
    row = db.get(User, me["id"])
    row.role = users.role(db, "administrator")
    db.commit()
    yield headers
    row.role = users.role(db, "traveller")
    db.commit()
