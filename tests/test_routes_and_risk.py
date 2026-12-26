from datetime import datetime

import pytest
from app.core.clock import IST
from app.services import risk
from app.services.intelligence import IntelligenceEngine
from app.services.risk import DEFAULT_RISK_CONFIG as CONFIG

CALM = dict.fromkeys(risk.COMPONENTS, 0)


def at(hour, month=12, day=28):  # a Monday
    return datetime(2026, month, day, hour, tzinfo=IST).isoformat()


def search(client, origin, destination, vehicle, when):
    r = client.post("/api/routes/search", json={"origin": origin, "destination": destination, "vehicle": vehicle, "depart_at": when})
    assert r.status_code == 200, r.text
    return r.json()


# ---- the formula ------------------------------------------------------------------------------------

def test_score_stays_between_0_and_100():
    assert risk.combine(CALM, CONFIG) == 0
    assert 0 < risk.combine(dict.fromkeys(risk.COMPONENTS, 100), CONFIG) <= 100


def test_more_danger_never_lowers_the_score():
    for name in risk.COMPONENTS:
        assert risk.combine(CALM | {name: 80}, CONFIG) > risk.combine(CALM | {name: 40}, CONFIG) > 0


def test_one_severe_danger_is_not_hidden_by_calm_values():
    assert risk.combine(CALM | {"weather": 100}, CONFIG) >= 60


def test_worst_segment_counts():
    calm_trip = risk.route_risk([(10, 300)], CONFIG)
    with_bad_stretch = risk.route_risk([(10, 300), (90, 5)], CONFIG)
    assert with_bad_stretch > calm_trip + 25


def test_weather_risk_orders_conditions():
    clear = risk.weather_risk(0, 15000, 5, "nh", "car")
    rain = risk.weather_risk(3, 8000, 5, "nh", "car")
    storm = risk.weather_risk(15, 600, 50, "nh", "car")
    assert clear == 0 < rain < storm
    assert risk.weather_risk(3, 8000, 5, "ghat", "motorcycle") > rain


# ---- real roads ---------------------------------------------------------------------------------------

def test_two_wheelers_are_kept_off_the_expressway(client):
    bike = search(client, "mysuru", "bengaluru", "motorcycle", at(9))["options"]
    best = next(o for o in bike if "fastest" in o["best_for"])
    assert "blr-mys-expressway" not in best["road_slugs"]
    assert any(o["blocked"] and "blr-mys-expressway" in o["road_slugs"] for o in bike)
    car = search(client, "mysuru", "bengaluru", "car", at(9))["options"]
    assert "blr-mys-expressway" in next(o for o in car if "fastest" in o["best_for"])["road_slugs"]


def test_bandipur_gate_uses_arrival_time_not_departure_time(client):
    # Leaving at 20:00 is before the 21:00 closing time, but you reach Bandipur after it.
    late = search(client, "mysuru", "ooty", "car", at(20))
    assert late["all_blocked"] and late["options"][0]["best_for"] == []
    assert any(a["text"]["title"]["en"] == "You would arrive during closing hours" for a in late["options"][0]["alerts"])
    assert not search(client, "mysuru", "ooty", "car", at(9))["all_blocked"]


def test_agumbe_truck_ban_is_only_in_the_monsoon(client):
    def agumbe_blocked(when):
        return any(o["blocked"] for o in search(client, "shivamogga", "udupi", "truck", when)["options"] if "agumbe-ghat" in o["road_slugs"])
    assert agumbe_blocked(at(10, month=7, day=6)) and not agumbe_blocked(at(10, month=12))


def test_vehicle_type_changes_the_time(client):
    car, truck = (search(client, "hassan", "mangaluru", v, at(10))["options"][0]["minutes"] for v in ("car", "truck"))
    assert truck > car * 1.2


def test_each_preference_has_one_winner(client):
    options = search(client, "bengaluru", "mangaluru", "car", at(9))["options"]
    labels = [label for o in options for label in o["best_for"]]
    assert sorted(labels) == ["balanced", "fastest", "safest"]
    assert len({tuple(g["en"] for g in o["ghats"]) for o in options}) >= 3  # really different routes


def test_score_and_safety_add_up_and_sources_are_named(client):
    for o in search(client, "bengaluru", "mangaluru", "car", at(9))["options"]:
        assert o["risk"] + o["safety"] == 100
        assert o["sources"] == {"weather": ["sample"], "traffic": "typical_pattern", "geometry": o["sources"]["geometry"]}


def test_closed_road_is_avoided(client, new_user, login):
    headers, _ = new_user()
    r = client.post("/api/reports", headers=headers, data={"category": "closure", "description": "Landslide, road blocked", "lat": 12.87, "lon": 75.65})
    report = r.json()
    assert report["road"] == "shiradi-ghat"
    before = search(client, "bengaluru", "mangaluru", "car", at(9))["options"]
    assert "shiradi-ghat" in next(o for o in before if "fastest" in o["best_for"])["road_slugs"]  # pending reports change nothing
    client.post(f"/api/admin/reports/{report['id']}/review", headers=login("admin"), json={"status": "approved"})
    today = datetime.now(IST).isoformat()
    after = search(client, "bengaluru", "mangaluru", "car", today)["options"]
    assert "shiradi-ghat" not in next(o for o in after if "fastest" in o["best_for"])["road_slugs"]


def test_route_with_stop(client):
    r = client.post("/api/routes/search", json={"origin": "mysuru", "destination": "mangaluru", "stops": ["hassan"], "depart_at": at(8)})
    for o in r.json()["options"]:
        assert "mys-hassan" in o["road_slugs"] or any("hassan" in s for s in o["road_slugs"])


@pytest.mark.parametrize("body, status", [
    ({"origin": "mysuru", "destination": "mysuru"}, 422), ({"origin": "mysuru", "destination": "atlantis"}, 404),
    ({"origin": "mysuru", "destination": "hassan", "vehicle": "boat"}, 422)])
def test_bad_route_requests(client, body, status):
    assert client.post("/api/routes/search", json=body).status_code == status


def test_admin_weights_change_scores(client, login, db):
    admin = login("admin")
    before = search(client, "mudigere", "ujire", "car", at(10))["options"][0]["risk"]
    config = client.get("/api/routes/risk-config").json()
    changed = config | {"strengths": config["strengths"] | {"ghat": 0.0}}
    assert client.put("/api/admin/risk-config", headers=admin, json=changed).status_code == 200
    assert search(client, "mudigere", "ujire", "car", at(10))["options"][0]["risk"] < before
    client.put("/api/admin/risk-config", headers=admin, json=config)


# ---- planner --------------------------------------------------------------------------------------------

def test_planner_suggests_a_better_time_when_the_gate_is_closed(client):
    r = client.post("/api/planner/plan", json={"origin": "mysuru", "destination": "ooty", "vehicle": "car", "preference": "safest", "depart_at": at(20)})
    plan = r.json()
    assert plan["route"]["blocked"] and plan["better_departure"] and not plan["better_departure"]["blocked"]
    assert "Do not start" in plan["sections"][0]["text"]["en"]
    assert plan["ai_summary"] is None  # works without any AI service


def test_planner_says_when_weather_is_not_live(client):
    r = client.post("/api/planner/plan", json={"origin": "mysuru", "destination": "madikeri", "vehicle": "motorcycle", "depart_at": at(9)})
    weather = next(s for s in r.json()["sections"] if s["kind"] == "weather")
    assert "sample weather" in weather["text"]["en"] and weather["text"]["kn"]


def test_departure_scan_reuses_the_same_route(db):
    out = IntelligenceEngine(db).departures(["gpt-bandipur"], "gundlupet", "car", datetime(2026, 12, 28, 19, tzinfo=IST))
    blocked = {datetime.fromisoformat(d["depart_at"]).astimezone(IST).hour for d in out if d["blocked"]}
    assert blocked >= {21, 22, 23, 0, 1} and 19 not in blocked
