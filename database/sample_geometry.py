"""Builds a believable SAMPLE shape for a ghat road.

It uses a "sine-generated curve", the formula geographers use for winding rivers
and mountain roads. The result has the right start, end and length, but the bends
are NOT the real ones. Run scripts/fetch_road_geometry.py to get the real shape.
"""
import math
import random

from app.services.geo import to_latlon, to_xy
from shapely import LineString
from shapely.ops import substring


def ghat_line(start: tuple[float, float], end: tuple[float, float], length_km: float,
              seed: str) -> list[tuple[float, float]]:
    """Tries different random bends until the road does not cross itself."""
    for attempt in range(400):
        points = _winding_line(start, end, length_km, random.Random(f"{seed}-{attempt}"))
        shape = LineString([to_xy(lat, lon) for lon, lat in points])
        if shape.is_simple and _arms_apart(shape):
            return points
    raise ValueError(f"No believable shape found for {seed}")


def _arms_apart(shape: LineString, gap_m: float = 28) -> bool:
    """Two arms of the road should not touch each other."""
    parts = [substring(shape, d, d + 150) for d in range(0, int(shape.length), 150)]
    return all(parts[i].distance(parts[j]) > gap_m for i in range(len(parts)) for j in range(i + 3, min(len(parts), i + 14)))


def _winding_line(start: tuple[float, float], end: tuple[float, float], length_km: float,
                  rng: random.Random) -> list[tuple[float, float]]:
    (x0, y0), (x1, y1) = to_xy(*start), to_xy(*end)
    target = math.hypot(x1 - x0, y1 - y0) / (length_km * 1000)  # straight distance / road distance
    step = 15.0
    steps = int(length_km * 1000 / step)

    # Each bend gets its own length and sharpness. Gentle ghats need shorter bends to feel like a ghat.
    shortest, longest, sweep_share = (480, 1050, 0.55) if target < 0.6 else (400, 800, 0.2)
    phases, sharpness = [], []
    phase, wave, gain = 0.0, 600.0, 1.0
    for _ in range(steps):
        if phase % math.pi < 2 * math.pi * step / wave:
            wave, gain = rng.uniform(shortest, longest), rng.uniform(0.7, 1.15)
        phase += 2 * math.pi * step / wave
        phases.append(phase)
        sharpness.append(gain)
    # The hillside itself also turns, over several kilometres.
    sweep_m, sweep_start = rng.uniform(5000, 9000), rng.uniform(0, 6.28)
    sweeps = [math.sin(sweep_start + 2 * math.pi * i * step / sweep_m) for i in range(steps)]

    def walk(omega: float) -> list[tuple[float, float]]:
        x = y = 0.0
        path = [(x, y)]
        for ph, g, sweep in zip(phases, sharpness, sweeps):
            heading = min(1.75, omega * g) * math.sin(ph) + sweep_share * omega * sweep
            x, y = x + step * math.cos(heading), y + step * math.sin(heading)
            path.append((x, y))
        return path

    low, high = 0.0, 2.3
    for _ in range(30):  # find how sharp the bends must be to give the right total length
        mid = (low + high) / 2
        ex, ey = walk(mid)[-1]
        low, high = (mid, high) if math.hypot(ex, ey) / (steps * step) > target else (low, mid)
    path = walk(low)

    # Turn and stretch the curve so that it starts and ends in the right places.
    ex, ey = path[-1]
    k = complex(x1 - x0, y1 - y0) / complex(ex, ey)
    points = [complex(x, y) * k + complex(x0, y0) for x, y in path]
    return [tuple(round(v, 6) for v in reversed(to_latlon(p.real, p.imag))) for p in points]
