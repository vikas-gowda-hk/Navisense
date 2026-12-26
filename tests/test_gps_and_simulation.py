from app.core.clock import utcnow
from app.models import Notification, VehiclePosition
from app.services import notifications
from app.services.messages import say

from simulation.engine import simulator


def fix(vehicle_id, lat, lon, **extra):
    return {"vehicle_id": vehicle_id, "lat": lat, "lon": lon, "speed_kmh": 30, "accuracy_m": 8, "recorded_at": utcnow().isoformat()} | extra


def add_vehicle(client, headers, category="motorcycle"):
    return client.post("/api/vehicles", headers=headers, json={"label": "Mine", "category": category}).json()


def run(seconds):
    for _ in range(seconds):
        simulator.tick(1)


# ---- GPS and privacy ---------------------------------------------------------------------------------------------

def test_gps_needs_consent(client, new_user, db):
    headers, _ = new_user()
    vehicle = add_vehicle(client, headers)
    assert client.post("/api/gps", headers=headers, json=fix(vehicle["id"], 13.0, 75.5)).json()["code"] == "gps_off"
    assert db.query(VehiclePosition).count() == 0
    client.patch("/api/users/me", headers=headers, json={"gps_opt_in": True})
    assert client.post("/api/gps", headers=headers, json=fix(vehicle["id"], 13.0, 75.5)).status_code == 200


def test_real_vehicles_are_public_only_inside_ghats(client, new_user, network):
    headers, _ = new_user()
    vehicle = add_vehicle(client, headers)
    client.patch("/api/users/me", headers=headers, json={"gps_opt_in": True})
    lat, lon = network.roads["mys-njd"].line.at(9000)
    client.post("/api/gps", headers=headers, json=fix(vehicle["id"], lat, lon))
    assert client.get("/api/gps/live").json() == []
    assert len(client.get("/api/gps/live", headers=headers).json()) == 1  # the owner still sees it
    lat, lon = network.ghat_road("charmadi").line.at(6000)
    client.post("/api/gps", headers=headers, json=fix(vehicle["id"], lat, lon))
    public = client.get("/api/gps/live").json()[0]
    assert public["id"] == vehicle["pseudonym"] and "label" not in public and "Test User" not in str(public)


def test_real_rider_is_warned_about_a_simulated_bus(client, new_user, login, network, db):
    """A real phone and the simulator meet in the same pipeline."""
    headers, _ = new_user()
    vehicle = add_vehicle(client, headers)
    client.patch("/api/users/me", headers=headers, json={"gps_opt_in": True})
    road = network.ghat_road("charmadi")
    turn = next(b for a, b in zip(road.turns, road.turns[1:]) if b.chainage_m - a.chainage_m > 260)
    admin = login("admin")
    client.post("/api/simulation/vehicles", headers=admin, json={
        "category": "bus", "road": road.slug, "km": (turn.chainage_m + 110) / 1000, "direction": -1, "speed_kmh": 10})
    run(4)
    for back in (190, 170, 150, 130):
        lat, lon = road.line.at(turn.chainage_m - back)
        r = client.post("/api/gps", headers=headers, json=fix(vehicle["id"], lat, lon)).json()
    assert r["direction"] == 1 and r["advice"]["state"] == "opposite_detected"
    note = db.query(Notification).filter(Notification.category == "ghat", Notification.severity != "caution").one()
    assert note.is_simulated  # the alert is labelled, because the bus is not real


def test_bad_gps_values(client, new_user):
    headers, _ = new_user()
    vehicle = add_vehicle(client, headers)
    client.patch("/api/users/me", headers=headers, json={"gps_opt_in": True})
    assert client.post("/api/gps", headers=headers, json=fix(vehicle["id"], 120, 75)).status_code == 422
    assert client.post("/api/gps", headers=headers, json=fix(vehicle["id"], 13, 75, recorded_at="2020-01-01T00:00:00Z")).json()["code"] == "bad_time"
    assert client.post("/api/gps", headers=new_user()[0], json=fix(vehicle["id"], 13, 75)).status_code == 404


# ---- notifications ---------------------------------------------------------------------------------------------------

def test_duplicates_are_blocked_and_preferences_respected(client, new_user, db):
    from app.models import User
    headers, me = new_user()
    user = db.get(User, me["id"])
    text = say("ghat_no_data", distance=100)
    assert notifications.notify(db, user, "ghat", "caution", text, "same-key")
    assert notifications.notify(db, user, "ghat", "caution", text, "same-key") is None
    prefs = me["notification_prefs"] | {"ghat": {"in_app": False, "browser": False, "voice": False, "email": False}}
    client.put("/api/users/me/notification-preferences", headers=headers, json=prefs)
    db.refresh(user)
    assert notifications.notify(db, user, "ghat", "caution", text, "new-key") is None
    client.post("/api/notifications/read", headers=headers)
    assert client.get("/api/notifications", headers=headers).json()["unread"] == 0


# ---- simulation -------------------------------------------------------------------------------------------------------

def test_ghat_scenario_produces_the_warning(client, login):
    client.post("/api/simulation/start", headers=login("admin"), json={"scenario": "ghat_meeting"})
    severities, slowed = set(), False
    for _ in range(90):
        simulator.tick(1)
        bike = simulator.advice.get("SIM-MOT-1")
        if bike and bike["opposing"]:
            severities.add((bike["severity"], bike["opposing"]["category"]))
        slowed |= simulator.movers["SIM-MOT-1"].current_kmh == 15
    assert ("critical", "bus") in severities and slowed
    assert all(v["is_simulated"] for v in client.get("/api/gps/live").json())


def test_wildlife_scenario_reaches_matching_trip(client, login, new_user):
    headers, _ = new_user()
    client.post("/api/trips", headers=headers, json={"origin": "mysuru", "destination": "ooty", "vehicle": "car", "preference": "fastest",
                                                     "depart_at": utcnow().isoformat()})
    client.post("/api/simulation/start", headers=login("admin"), json={"scenario": "elephant_crossing"})
    run(16)
    assert {w["status"] for w in client.get("/api/wildlife").json()} == {"verified", "unverified"}
    items = client.get("/api/notifications", headers=headers).json()["items"]
    assert any(n["category"] == "wildlife" and n["is_simulated"] for n in items)


def test_traffic_scenario_queue_grows_then_shrinks(client, login):
    client.post("/api/simulation/start", headers=login("admin"), json={"scenario": "highway_accident"})
    run(44)
    incident = client.get("/api/traffic/overview").json()["incidents"][0]
    peak = incident["queue_m"]
    assert peak > 1000 and incident["is_simulated"]
    run(15)
    detail = client.get(f"/api/traffic/incidents/{incident['id']}").json()
    assert detail["queue_m"] < peak and len(detail["history"]) > 40


def test_weather_scenario_changes_route_scores(client, login):
    body = {"origin": "sakleshpur", "destination": "uppinangady", "vehicle": "car", "depart_at": utcnow().isoformat()}

    def shiradi():
        return next(o for o in client.post("/api/routes/search", json=body).json()["options"] if "shiradi-ghat" in o["road_slugs"])
    before = shiradi()["parts"]["weather"]
    client.post("/api/simulation/start", headers=login("admin"), json={"scenario": "monsoon_shiradi"})
    run(5)
    after = shiradi()
    assert after["parts"]["weather"] > before and after["includes_simulated"] and "simulated" in after["sources"]["weather"]


def test_sos_scenario_is_a_demo(client, login):
    client.post("/api/simulation/start", headers=login("admin"), json={"scenario": "agumbe_sos"})
    run(6)
    event = client.get("/api/admin/emergencies", headers=login("admin")).json()[0]
    assert event["is_demo"] and event["status"] == "active"


def test_pause_reverse_speed_and_stop(client, login):
    admin = login("admin")
    client.post("/api/simulation/start", headers=admin, json={"scenario": "elephant_crossing"})
    run(8)
    client.post("/api/simulation/pause", headers=admin)
    before = simulator.movers["SIM-CAR-1"].chainage_m
    run(5)
    assert simulator.movers["SIM-CAR-1"].chainage_m == before
    client.post("/api/simulation/resume", headers=admin)
    state = client.patch("/api/simulation/vehicles/SIM-CAR-1", headers=admin, json={"speed_kmh": 60, "reverse": True}).json()
    car = next(v for v in state["vehicles"] if v["id"] == "SIM-CAR-1")
    assert (car["speed_kmh"], car["direction"]) == (60, -1)
    run(2)
    assert simulator.movers["SIM-CAR-1"].chainage_m < before
    client.post("/api/simulation/stop", headers=admin)
    assert client.get("/api/gps/live").json() == [] and client.get("/api/wildlife").json() == []
    assert client.post("/api/simulation/pause", headers=admin).status_code == 409


def test_websocket_streams_the_simulation(client, login):
    admin = login("admin")
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"token": admin["Authorization"].split()[1]})
        assert ws.receive_json()["type"] == "vehicles"


def test_websocket_survives_bad_visitors(client):
    with client.websocket_connect("/ws"):
        pass  # leaves at once
    for hello in ("not json", '{"token": "forged"}'):
        with client.websocket_connect("/ws") as ws:
            ws.send_text(hello)
            assert ws.receive()["type"] == "websocket.close"


def test_health_and_docs(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert len(client.get("/openapi.json").json()["paths"]) > 50
