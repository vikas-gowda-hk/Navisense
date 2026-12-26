"""Geometry helpers that work in metres along a road.

"Chainage" is the distance in metres from the start of a road, the same idea as
kilometre stones. It is far more useful than a compass heading on a ghat, where
a vehicle can point in every direction while still going uphill.
"""
import math

from shapely import LineString, Point
from shapely.ops import substring

M_PER_DEG_LAT = 110_574.0
LAT0 = 12.9  # middle of the area we cover; keeps the flat projection accurate enough
M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(LAT0))


def to_xy(lat: float, lon: float) -> tuple[float, float]:
    return lon * M_PER_DEG_LON, lat * M_PER_DEG_LAT


def to_latlon(x: float, y: float) -> tuple[float, float]:
    return y / M_PER_DEG_LAT, x / M_PER_DEG_LON


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.dist(to_xy(*a), to_xy(*b))


class RoadLine:
    """A road's shape, addressed by chainage in real road metres."""

    def __init__(self, lonlat: list[tuple[float, float]], length_km: float):
        self.xy = LineString([to_xy(lat, lon) for lon, lat in lonlat])
        self.length_m = length_km * 1000
        # Sample lines are straighter than the real road, so scale between the two.
        self.scale = self.xy.length / self.length_m

    def at(self, chainage_m: float) -> tuple[float, float]:
        p = self.xy.interpolate(max(0.0, min(chainage_m, self.length_m)) * self.scale)
        return to_latlon(p.x, p.y)

    def part(self, from_m: float, to_m: float, reverse: bool = False) -> list[list[float]]:
        """[[lat, lon], ...] between two chainages."""
        line = substring(self.xy, from_m * self.scale, to_m * self.scale)
        points = [[round(v, 5) for v in to_latlon(x, y)] for x, y in line.coords]
        return points[::-1] if reverse else points

    def locate(self, lat: float, lon: float, near_m: float | None = None,
               window_m: float = 400) -> tuple[float, float]:
        """Returns (chainage, distance from the road).

        On hairpins two arms of the road can be only metres apart, so a noisy GPS
        point may be closer to the wrong arm. When the last chainage is known we
        search only around it, and fall back to the whole road if that fails.
        """
        p = Point(to_xy(lat, lon))
        if near_m is not None:
            start = max(0.0, (near_m - window_m) * self.scale)
            end = min(self.xy.length, (near_m + window_m) * self.scale)
            local = substring(self.xy, start, end)
            if local.distance(p) < 60:
                return (start + local.project(p)) / self.scale, local.distance(p)
        return self.xy.project(p) / self.scale, self.xy.distance(p)


def smooth(points: list[tuple[float, float]], per_span: int = 12) -> list[tuple[float, float]]:
    """Catmull-Rom curve through a few (lat, lon) waypoints. Returns (lon, lat) pairs."""
    padded = [points[0], *points, points[-1]]
    out = []
    for p0, p1, p2, p3 in zip(padded, padded[1:], padded[2:], padded[3:]):
        for i in range(per_span):
            t = i / per_span
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2
                                    + (3 * b - a - 3 * c + d) * t**3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(points[-1])
    return [(round(lon, 5), round(lat, 5)) for lat, lon in out]


def find_blind_turns(line: RoadLine, step_m: float = 10, window_m: float = 120,
                     min_angle: float = 55, spacing_m: float = 180) -> list[dict]:
    """Finds sharp bends from the road shape: how far does the road swing within `window_m`?

    These are candidates found by geometry, not surveyed blind spots. An
    administrator can correct, add or switch off any of them.
    """
    n = int(line.length_m / step_m)
    pts = [line.xy.interpolate(i * step_m * line.scale) for i in range(n + 1)]
    heads = [math.degrees(math.atan2(b.y - a.y, b.x - a.x)) for a, b in zip(pts, pts[1:])]
    turn = [0.0] + [(b - a + 180) % 360 - 180 for a, b in zip(heads, heads[1:])]
    half = int(window_m / step_m / 2)
    swing = [abs(sum(turn[max(0, i - half): i + half])) for i in range(len(turn))]

    found: list[dict] = []
    for i in sorted(range(len(swing)), key=lambda i: -swing[i]):
        if swing[i] < min_angle:
            break
        chainage = i * step_m
        if chainage < 60 or chainage > line.length_m - 60:
            continue
        if all(abs(chainage - other["chainage_m"]) >= spacing_m for other in found):
            angle = swing[i]
            severity = "hairpin" if angle >= 120 else "sharp" if angle >= 85 else "moderate"
            found.append({"chainage_m": float(chainage), "severity": severity, "angle": round(angle)})
    return sorted(found, key=lambda turn: turn["chainage_m"])
