"""The traffic-queue rules shared by the data generator, the baseline and the app.

Idea: while an incident blocks lanes, cars arrive faster than they leave, so a
queue grows. After it is cleared, the queue shrinks at (capacity - inflow).
"""
import math
from pathlib import Path

MODEL_DIR = Path(__file__).parent / "models"

FEATURES = ["incident", "severity", "lanes_total", "lanes_blocked", "queue_m", "inflow_vph", "outflow_vph",
            "speed_kmh", "hour", "is_weekend", "rain_mm"]
INCIDENTS = ("congestion", "accident", "breakdown", "closure", "construction", "bottleneck")
CLEAR_MINUTES = {1: 12, 2: 28, 3: 60}  # typical time to clear a minor / moderate / major incident (assumption)
CLEAR_FACTOR = {"congestion": 0.4, "accident": 1.0, "breakdown": 0.8, "closure": 1.5, "construction": 1.4,
                "bottleneck": 0.5}
LANE_CAPACITY = 1500      # vehicles per hour per lane, mixed traffic (assumption)
VEHICLE_SPACING_M = 7.5   # one queued vehicle, including the gap
# Share of peak traffic for each hour of the day (assumption, two peaks).
HOURLY = [.12, .08, .07, .08, .14, .28, .48, .72, .95, 1.0, .88, .78, .74, .72, .72, .78, .90, 1.0, .98, .84, .62, .44,
          .30, .20]


def feature_row(row: dict) -> list[float]:
    """The numbers the model sees, always in the order of FEATURES."""
    return [float(INCIDENTS.index(row[name])) if name == "incident" else float(row[name]) for name in FEATURES]


def queue_vehicles(queue_m: float, lanes: int) -> float:
    return queue_m / VEHICLE_SPACING_M * lanes


def expected_clear_minutes(incident: str, severity: int, rain_mm: float) -> float:
    return CLEAR_MINUTES[severity] * CLEAR_FACTOR[incident] * (1 + min(rain_mm, 20) * 0.02)


def recovery_minutes(row: dict, clear_minutes: float, limit: int = 360) -> float:
    """Steps through the queue minute by minute until it is gone."""
    lanes = row["lanes_total"]
    queue = queue_vehicles(row["queue_m"], lanes)
    capacity = LANE_CAPACITY * lanes * (0.9 if row["rain_mm"] < 5 else 0.78)
    start_level = HOURLY[int(row["hour"]) % 24]
    for minute in range(1, limit + 1):
        hour = (row["hour"] + minute / 60) % 24
        i = int(hour)
        level = HOURLY[i] + (HOURLY[(i + 1) % 24] - HOURLY[i]) * (hour - i)
        inflow = row["inflow_vph"] * level / start_level
        outflow = row["outflow_vph"] if minute <= clear_minutes else capacity
        queue = max(0.0, queue + (inflow - outflow) / 60)
        if minute > clear_minutes and queue < 3:
            return float(minute)
    return float(limit)


def baseline_minutes(row: dict) -> float:
    """The simple formula the machine-learning model has to beat."""
    clear = expected_clear_minutes(row["incident"], row["severity"], row["rain_mm"])
    queue = queue_vehicles(row["queue_m"], row["lanes_total"])
    queue += max(0.0, row["inflow_vph"] - row["outflow_vph"]) / 60 * clear
    spare = max(150.0, LANE_CAPACITY * row["lanes_total"] * 0.9 - row["inflow_vph"])
    return min(360.0, clear + queue / spare * 60)


def lognormal(rng, median: float, sigma: float = 0.45) -> float:
    return float(median * math.exp(rng.normal(0, sigma)))
