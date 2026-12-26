"""The road network, loaded from PostGIS once and kept in memory for fast lookups."""
from dataclasses import dataclass, field

import networkx as nx
from geoalchemy2.shape import to_shape
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models import BlindTurn, ForestZone, GhatZone, Place, Road, RoadRule, RoadSegment
from app.models.common import lat_lon
from app.services.geo import RoadLine, distance_m


@dataclass
class PlaceInfo:
    slug: str
    name: dict[str, str]
    lat: float
    lon: float
    selectable: bool


@dataclass
class TurnInfo:
    id: int
    chainage_m: float
    severity: str
    warn_m: float
    source: str
    lat: float
    lon: float


@dataclass
class RoadInfo:
    id: int
    slug: str
    name: str
    start: str
    end: str
    road_class: str
    length_km: float
    coverage: str
    geometry_source: str
    line: RoadLine
    ghat: dict | None
    forest: dict | None
    segments: list[tuple[float, float]] = field(default_factory=list)
    turns: list[TurnInfo] = field(default_factory=list)
    rules: list[RoadRule] = field(default_factory=list)

    def segment_at(self, chainage_m: float) -> tuple[float, float]:
        return next((s for s in self.segments if chainage_m <= s[1]), self.segments[-1])


@dataclass(frozen=True)
class Leg:
    road: RoadInfo
    reverse: bool

    def chainage(self, along_m: float) -> float:
        """Road chainage after travelling `along_m` metres on this leg."""
        return self.road.length_km * 1000 - along_m if self.reverse else along_m


class RoadNetwork:
    def __init__(self, db: Session):
        self.places = {}
        by_id = {}
        for p in db.scalars(select(Place)):
            lat, lon = lat_lon(p.geom)
            info = PlaceInfo(p.slug, {"en": p.name_en, "kn": p.name_kn}, lat, lon, p.selectable)
            self.places[p.slug] = by_id[p.id] = info
        ghats = {g.id: {"slug": g.slug, "name": {"en": g.name_en, "kn": g.name_kn}} for g in db.scalars(select(GhatZone))}
        forests = {f.id: {"slug": f.slug, "name": {"en": f.name_en, "kn": f.name_kn}, "base_risk": f.base_risk}
                   for f in db.scalars(select(ForestZone))}
        self.roads: dict[str, RoadInfo] = {}
        for r in db.scalars(select(Road)):
            self.roads[r.slug] = RoadInfo(
                r.id, r.slug, r.name, by_id[r.start_id].slug, by_id[r.end_id].slug, r.road_class, r.length_km,
                r.coverage, r.geometry_source, RoadLine(list(to_shape(r.geom).coords), r.length_km),
                ghats.get(r.ghat_id), forests.get(r.forest_id))
        self.by_id = {r.id: r for r in self.roads.values()}
        for s in db.scalars(select(RoadSegment).order_by(RoadSegment.road_id, RoadSegment.seq)):
            self.by_id[s.road_id].segments.append((s.from_m, s.to_m))
        for t in db.scalars(select(BlindTurn).where(BlindTurn.is_active).order_by(BlindTurn.chainage_m)):
            lat, lon = lat_lon(t.geom)
            self.by_id[t.road_id].turns.append(TurnInfo(t.id, t.chainage_m, t.severity, t.warn_m, t.source, lat, lon))
        for rule in db.scalars(select(RoadRule).where(RoadRule.is_active)):
            self.by_id[rule.road_id].rules.append(rule)

        self.graph = nx.Graph()
        for r in self.roads.values():
            self.graph.add_edge(r.start, r.end, road=r)

    def place(self, slug: str) -> PlaceInfo:
        if slug not in self.places:
            raise not_found("Place")
        return self.places[slug]

    def road(self, slug: str) -> RoadInfo:
        if slug not in self.roads:
            raise not_found("Road")
        return self.roads[slug]

    def ghat_road(self, ghat_slug: str) -> RoadInfo:
        for r in self.roads.values():
            if r.ghat and r.ghat["slug"] == ghat_slug:
                return r
        raise not_found("Ghat")

    def legs(self, nodes: list[str]) -> list[Leg]:
        out = []
        for a, b in zip(nodes, nodes[1:]):
            road = self.graph.edges[a, b]["road"]
            out.append(Leg(road, reverse=road.start != a))
        return out

    def nearest_road(self, lat: float, lon: float, max_m: float = 2000) -> tuple[RoadInfo, float, float] | None:
        """(road, chainage, distance) of the closest road, or None when nothing is near."""
        best = min(((r, *r.line.locate(lat, lon)) for r in self.roads.values()), key=lambda hit: hit[2])
        return best if best[2] <= max_m else None

    def nearest_place(self, lat: float, lon: float) -> PlaceInfo:
        return min((p for p in self.places.values() if p.selectable),
                   key=lambda p: distance_m((lat, lon), (p.lat, p.lon)))


_network: RoadNetwork | None = None


def get_network(db: Session) -> RoadNetwork:
    global _network
    if _network is None:
        _network = RoadNetwork(db)
    return _network


def reload_network() -> None:
    """Call after an administrator edits bends or road rules."""
    global _network
    _network = None
