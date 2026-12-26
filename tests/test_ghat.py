"""Ghat warnings. The key promise: Navisense never says that a bend is clear."""
import inspect
from datetime import timedelta

import pytest
from app.core.clock import utcnow
from app.services import ghat, messages
from app.services.gps import locate
from app.services.live import LiveVehicle


@pytest.fixture
def road(network):
    return network.ghat_road("charmadi")


@pytest.fixture
def turn(road):
    """A bend with no other bend close before it, so that it is the next one."""
    return next(b for a, b in zip(road.turns, road.turns[1:]) if b.chainage_m - a.chainage_m > 260)


def vehicle(road, chainage, direction, category="car", id=1, speed=30, age=0, accuracy=6):
    lat, lon = road.line.at(chainage)
    return LiveVehicle(id, f"T-{id}", category, lat, lon, speed, accuracy, utcnow() - timedelta(seconds=age), road.slug,
                       chainage, direction, in_ghat=True)


def test_bus_from_the_other_side_gives_critical_warning(road, turn):
    me = vehicle(road, turn.chainage_m - 100, 1, "motorcycle")
    bus = vehicle(road, turn.chainage_m + 80, -1, "bus", id=2, speed=22)
    advice = ghat.evaluate(me, [me, bus], road)
    assert advice.state == ghat.OPPOSITE_DETECTED and advice.severity == "critical"
    assert "bus" in advice.text["body"]["en"] and "opposite direction" in advice.text["body"]["en"]
    assert advice.wait is not None and advice.confidence > 80


def test_warning_works_in_both_directions(road, turn):
    me = vehicle(road, turn.chainage_m + 100, -1)
    truck = vehicle(road, turn.chainage_m - 80, 1, "truck", id=2)
    advice = ghat.evaluate(me, [truck], road)
    assert advice.state == ghat.OPPOSITE_DETECTED


def test_no_vehicle_means_no_data_not_clear(road, turn):
    advice = ghat.evaluate(vehicle(road, turn.chainage_m - 100, 1), [], road)
    assert advice.state == ghat.NO_DATA
    assert "does not mean the road is clear" in advice.text["body"]["en"]
    assert advice.confidence == 0


def test_there_is_no_clear_state():
    assert set(ghat.STATES) == {"opposite_detected", "opposite_stale", "no_data"}
    for title_en, _, body_en, _ in messages._TEXT.values():
        for phrase in ("road is clear", "safe to cross", "safe to proceed", "no vehicles ahead"):
            assert phrase not in (title_en + body_en).lower().replace("does not mean the road is clear", "")
    assert "u-turn" not in inspect.getsource(messages).lower()


def test_vehicle_going_the_same_way_is_not_a_threat(road, turn):
    me = vehicle(road, turn.chainage_m - 100, 1)
    assert ghat.evaluate(me, [vehicle(road, turn.chainage_m + 50, 1, "bus", id=2)], road).state == ghat.NO_DATA


def test_unknown_direction_is_treated_as_possible_threat(road, turn):
    me = vehicle(road, turn.chainage_m - 100, 1)
    assert ghat.evaluate(me, [vehicle(road, turn.chainage_m + 50, 0, "bus", id=2)], road).state == ghat.OPPOSITE_DETECTED


def test_old_position_is_reported_as_old(road, turn):
    me = vehicle(road, turn.chainage_m - 100, 1)
    advice = ghat.evaluate(me, [vehicle(road, turn.chainage_m + 60, -1, "bus", id=2, age=30)], road)
    assert advice.state == ghat.OPPOSITE_STALE and advice.data_age_s >= 30
    assert "position now is unknown" in advice.text["body"]["en"]


def test_very_old_position_is_ignored(road, turn):
    me = vehicle(road, turn.chainage_m - 100, 1)
    assert ghat.evaluate(me, [vehicle(road, turn.chainage_m + 60, -1, "bus", id=2, age=100)], road).state == ghat.NO_DATA


def test_vehicle_already_passed_is_ignored(road, turn):
    me = vehicle(road, turn.chainage_m - 100, 1)
    assert ghat.evaluate(me, [vehicle(road, turn.chainage_m - 200, -1, "bus", id=2)], road).state == ghat.NO_DATA


def test_confidence_drops_with_age_and_bad_gps():
    assert ghat.data_confidence(0, 5) > ghat.data_confidence(20, 5) > ghat.data_confidence(50, 5)
    assert ghat.data_confidence(0, 5) > ghat.data_confidence(0, 80)


def test_direction_comes_from_road_progress_not_compass(road):
    """Climb the whole ghat. The compass turns every way; the direction must stay uphill."""
    import app.services.network as net
    from app.services.network import RoadNetwork  # noqa: F401
    previous, seen = None, set()
    for metre in range(200, 8000, 40):
        v = vehicle(road, metre, 0, speed=30)
        v.road = v.chainage_m = None
        v.updated_at = utcnow()
        locate(net._network, v, previous)
        if previous and len(v.trail) >= 2:
            seen.add(v.direction)
        assert abs(v.chainage_m - metre) < 25
        previous = v
    assert seen == {1}


def test_occupancy_never_says_empty(road):
    status = ghat.road_status(road, [vehicle(road, 1500, 1), vehicle(road, 1600, -1, "bus", id=2)])
    busy = next(s for s in status["segments"] if s["vehicles"])
    assert (busy["up"], busy["down"], busy["heavy"], busy["density"]) == (1, 1, 1, "high")
    assert {s["density"] for s in status["segments"] if not s["vehicles"]} == {"no_data"}


def test_ghat_is_split_into_one_km_segments_and_admin_can_change_it(client, login, road):
    assert len(road.segments) == 23
    admin = login("admin")
    assert client.put("/api/admin/ghats/charmadi/segments", headers=admin, json={"size_m": 500}).json()["segments"] == 46
    client.put("/api/admin/ghats/charmadi/segments", headers=admin, json={"size_m": 1000})


def test_admin_can_add_and_switch_off_a_bend(client, login):
    admin = login("admin")
    count = len(client.get("/api/ghats/charmadi").json()["turns"])
    turn_id = client.post("/api/admin/ghats/charmadi/turns", headers=admin, json={"chainage_m": 333, "severity": "hairpin"}).json()["id"]
    assert len(client.get("/api/ghats/charmadi").json()["turns"]) == count + 1
    client.patch(f"/api/admin/turns/{turn_id}", headers=admin, json={"is_active": False})
    assert len(client.get("/api/ghats/charmadi").json()["turns"]) == count
