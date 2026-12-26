"""The route risk score.

    segment risk = 100 x (1 - (1 - s1 x c1) x (1 - s2 x c2) x ...)
                   c = one danger, 0 to 1      s = its strength, 0 to 1
    route risk   = 0.6 x average segment risk (by travel time) + 0.4 x worst segment risk
    safety score = 100 - route risk

Each danger "takes a bite" out of the safety that is left. A plain weighted average
would let four calm values hide one severe danger; this formula does not. The worst
segment part stops one bad ghat from being hidden by a long, easy highway.

The strengths are design choices that administrators can edit. They are NOT a
scientifically validated safety measurement, and the app says so.
"""
from datetime import datetime

from app.core.clock import to_ist

COMPONENTS = ("traffic", "weather", "wildlife", "restriction", "ghat")
DEFAULT_RISK_CONFIG = {
    "strengths": {"traffic": 0.30, "weather": 0.70, "wildlife": 0.60, "restriction": 0.60, "ghat": 0.65},
    "average_share": 0.6,
    "levels": {"moderate": 30, "high": 55},
}

# Heavy and two-wheeled vehicles have more trouble on narrow bends (assumption).
GHAT_VEHICLE_FACTOR = {"motorcycle": 1.1, "car": 1.0, "bus": 1.25, "truck": 1.35}
WILDLIFE_VEHICLE_FACTOR = {"motorcycle": 1.25, "car": 1.0, "bus": 0.9, "truck": 0.9}
WEATHER_VEHICLE_FACTOR = {"motorcycle": 1.25, "car": 1.0, "bus": 1.0, "truck": 1.05}


def clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def level(score: float, config: dict) -> str:
    if score >= config["levels"]["high"]:
        return "high"
    return "moderate" if score >= config["levels"]["moderate"] else "low"


def combine(components: dict[str, float], config: dict) -> float:
    safety_left = 1.0
    for name in COMPONENTS:
        safety_left *= 1 - config["strengths"][name] * clamp(components[name]) / 100
    return clamp(100 * (1 - safety_left))


def route_risk(segments: list[tuple[float, float]], config: dict) -> float:
    """`segments` is [(risk, minutes), ...]."""
    minutes = sum(m for _, m in segments) or 1
    average = sum(risk * m for risk, m in segments) / minutes
    share = config["average_share"]
    return clamp(share * average + (1 - share) * max(risk for risk, _ in segments))


def is_night(moment: datetime) -> bool:
    hour = to_ist(moment).hour
    return hour >= 19 or hour < 6


def weather_risk(rain_mm: float, visibility_m: float, wind_kmh: float, road_class: str, vehicle: str) -> float:
    rain = 0 if rain_mm < 0.2 else 15 + min(60, rain_mm * 6)
    fog = 0 if visibility_m >= 5000 else 80 * (1 - visibility_m / 5000) ** 1.3
    wind = max(0, (wind_kmh - 30) * 1.5)
    exposed = 1.3 if road_class in ("ghat", "forest") else 1.0
    return clamp((max(rain, fog) + 0.4 * min(rain, fog) + wind) * exposed * WEATHER_VEHICLE_FACTOR[vehicle])


def ghat_risk(turns_per_km: float, hairpins_per_km: float, vehicle: str, moment: datetime, occupancy: int = 0) -> float:
    base = 30 + 10 * min(3, turns_per_km) + 15 * min(2, hairpins_per_km)
    if is_night(moment):
        base += 15
    return clamp((base + min(15, 3 * occupancy)) * GHAT_VEHICLE_FACTOR[vehicle])


def forest_risk(base: float, moment: datetime, vehicle: str) -> float:
    """Animals cross most around dawn, dusk and at night."""
    hour = to_ist(moment).hour
    factor = 1.0 if hour in (5, 6, 7, 17, 18, 19) else 0.9 if is_night(moment) else 0.5
    return clamp(base * factor * WILDLIFE_VEHICLE_FACTOR[vehicle])


def sighting_risk(species_risk: float, confidence: float, age_share: float) -> float:
    """`age_share` runs from 0 (just seen) to 1 (about to expire)."""
    return clamp(species_risk * confidence * (1 - 0.5 * age_share))
