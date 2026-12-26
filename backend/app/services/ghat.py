"""Ghat road intelligence: who might meet you at the next blind bend?

The most important rule in this file: there is no "clear" result. A bend with no
reported vehicle returns NO_DATA, because a bus without the app is invisible to us.
"""
import math
from dataclasses import dataclass
from datetime import datetime

from app.core.clock import utcnow
from app.services.live import FRESH_S, STALE_S, LiveVehicle
from app.services.messages import VEHICLE, say
from app.services.network import RoadInfo, TurnInfo

OPPOSITE_DETECTED, OPPOSITE_STALE, NO_DATA = "opposite_detected", "opposite_stale", "no_data"
STATES = (OPPOSITE_DETECTED, OPPOSITE_STALE, NO_DATA)
HEAVY = ("bus", "truck")
LOOK_AHEAD_S = 14       # warn at least this many seconds before the bend
OPPOSITE_WINDOW_S = 25  # how far beyond the bend to look, in seconds of the other vehicle's travel
MEET_WITHIN_S = 15      # both arrive this close together: they may meet on the bend


@dataclass
class Advice:
    state: str
    severity: str
    turn: TurnInfo
    distance_m: float
    text: dict
    opposing: dict | None = None
    confidence: int = 0  # confidence in the DATA, 0-100. Never confidence that the road is empty.
    data_age_s: int | None = None
    wait: dict | None = None

    def dict(self) -> dict:
        return {"state": self.state, "severity": self.severity, "distance_m": round(self.distance_m),
                "turn": {"id": self.turn.id, "severity": self.turn.severity, "chainage_m": self.turn.chainage_m,
                         "lat": self.turn.lat, "lon": self.turn.lon},
                "text": self.text, "opposing": self.opposing, "confidence": self.confidence,
                "data_age_s": self.data_age_s, "wait": self.wait}


def direction_from_trail(trail: list[float], previous: int) -> int:
    """Compares chainages, not compass headings, so hairpins do not confuse it."""
    if len(trail) < 2 or abs(trail[-1] - trail[0]) < 8:  # less than normal GPS noise
        return previous
    return 1 if trail[-1] > trail[0] else -1


def data_confidence(age_s: float, accuracy_m: float) -> int:
    freshness = math.exp(-age_s / 25)
    precision = min(1.0, 15 / max(accuracy_m, 1))
    return round(100 * freshness * (0.4 + 0.6 * precision))


def next_turn(road: RoadInfo, me: LiveVehicle) -> tuple[TurnInfo, float] | None:
    ahead = [(t, (t.chainage_m - me.chainage_m) * me.direction) for t in road.turns]
    ahead = [(t, d) for t, d in ahead if d > -15]  # still on the bend until 15 m after its middle
    return min(ahead, key=lambda item: item[1]) if ahead else None


def evaluate(me: LiveVehicle, others: list[LiveVehicle], road: RoadInfo, now: datetime | None = None) -> Advice | None:
    """Advice for one vehicle, or None when no bend is near or its direction is unknown."""
    if me.chainage_m is None or me.direction == 0:
        return None
    upcoming = next_turn(road, me)
    if upcoming is None:
        return None
    turn, distance = upcoming
    speed = max(me.speed_kmh, 5) / 3.6
    if distance > max(turn.warn_m, speed * LOOK_AHEAD_S):
        return None

    now = now or utcnow()
    candidates = []
    for other in others:
        if other.vehicle_id == me.vehicle_id or other.road != road.slug or other.chainage_m is None:
            continue
        if other.direction == me.direction:
            continue  # same way; an unknown direction is kept, to be on the safe side
        beyond = (other.chainage_m - turn.chainage_m) * me.direction  # > 0: on the far side of the bend
        age = other.age_s(now)
        other_speed = max(other.speed_kmh, 5) / 3.6
        window = max(turn.warn_m, other_speed * OPPOSITE_WINDOW_S)
        still_ahead_of_me = (other.chainage_m - me.chainage_m) * me.direction > 0
        if still_ahead_of_me and beyond <= window + other_speed * min(age, STALE_S) and age <= STALE_S:
            candidates.append((other, beyond, age, other_speed))

    if not candidates:
        return Advice(NO_DATA, "caution", turn, distance, say("ghat_no_data", distance=_round(distance)))

    # The most urgent one: fresh before old, heavy before light, then the nearest.
    other, beyond, age, other_speed = min(
        candidates, key=lambda c: (c[2] > FRESH_S, c[0].category not in HEAVY, abs(c[1])))
    vehicle = VEHICLE[other.category]
    info = {"id": other.pseudonym, "category": other.category, "speed_kmh": round(other.speed_kmh),
            "distance_from_turn_m": round(abs(beyond)), "is_simulated": other.is_simulated}
    confidence = data_confidence(age, other.accuracy_m)
    if age > FRESH_S:
        return Advice(OPPOSITE_STALE, "warning", turn, distance,
                      say("ghat_stale", vehicle=vehicle, distance=_round(distance), age=round(age)),
                      info, confidence, round(age))
    heavy = other.category in HEAVY
    gap_s = abs(max(distance, 0) / speed - max(beyond, 0) / other_speed)
    severity = "critical" if heavy and gap_s <= MEET_WITHIN_S else "warning"
    return Advice(OPPOSITE_DETECTED, severity, turn, distance,
                  say("ghat_heavy_opposite" if heavy else "ghat_opposite", vehicle=vehicle, distance=_round(distance)),
                  info, confidence, round(age),
                  say("ghat_wait", vehicle=vehicle) if heavy and distance > 60 else None)


def _round(distance: float) -> int:
    return max(10, round(distance / 10) * 10)


def road_status(road: RoadInfo, vehicles: list[LiveVehicle], now: datetime | None = None) -> dict:
    """Occupancy per 1 km segment, from participating vehicles only."""
    now = now or utcnow()
    seen = [v for v in vehicles if v.road == road.slug and v.chainage_m is not None and v.age_s(now) <= STALE_S]
    segments = []
    for from_m, to_m in road.segments:
        here = [v for v in seen if from_m <= v.chainage_m < to_m or v.chainage_m == to_m == road.length_km * 1000]
        up, down = sum(v.direction == 1 for v in here), sum(v.direction == -1 for v in here)
        heavy = sum(v.category in HEAVY for v in here)
        segments.append({"from_km": round(from_m / 1000, 1), "to_km": round(to_m / 1000, 1), "vehicles": len(here),
                         "up": up, "down": down, "heavy": heavy,
                         "turns": sum(from_m <= t.chainage_m < to_m for t in road.turns),
                         "density": "no_data" if not here else "high" if len(here) >= 4 or (up and down and heavy)
                         else "moderate" if len(here) >= 2 else "low"})
    speeds = [v.speed_kmh for v in seen]
    return {"vehicles": len(seen), "up": sum(v.direction == 1 for v in seen), "down": sum(v.direction == -1 for v in seen),
            "heavy": sum(v.category in HEAVY for v in seen),
            "average_speed_kmh": round(sum(speeds) / len(speeds)) if speeds else None,
            "newest_data_age_s": round(min(v.age_s(now) for v in seen)) if seen else None, "segments": segments}
