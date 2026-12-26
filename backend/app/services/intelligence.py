"""The central intelligence engine.

Every module feeds this class: road rules, traffic, weather, wildlife, ghat data
and community reports go in; scored routes and relevant alerts come out.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import islice, product

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import to_ist, utcnow
from app.core.errors import AppError
from app.models import AppSetting, CommunityReport, RoadRule, TrafficIncident, Trip, User, WildlifeReport, WildlifeSpecies
from app.services import community, risk, traffic, wildlife
from app.services.live import live_fleet
from app.services.messages import INCIDENT, pair, say
from app.services.network import Leg, RoadInfo, get_network
from app.services.notifications import notify
from app.services.weather import Weather, condition, weather_service

BASE_SPEED = {"expressway": 85, "nh": 62, "sh": 48, "ghat": 28, "forest": 38}  # km/h for a car (assumption)
VEHICLE_SPEED = {"motorcycle": 0.95, "car": 1.0, "bus": 0.8, "truck": 0.68}
PREFERENCES = ("fastest", "safest", "balanced")
MAX_CANDIDATES, MAX_OPTIONS = 24, 4
CLOSE_CALL = 3  # routes within 3 risk points count as equally safe, so the quicker one wins
SEVERITY_ORDER = {"critical": 0, "warning": 1, "caution": 2, "info": 3}


@dataclass
class Hazards:
    """Everything currently active on one road."""
    incidents: list[TrafficIncident] = field(default_factory=list)
    reports: list[CommunityReport] = field(default_factory=list)
    wildlife: list[tuple[WildlifeReport, WildlifeSpecies]] = field(default_factory=list)


def rule_applies(rule: RoadRule, vehicle: str, moment: datetime) -> bool:
    local = to_ist(moment)
    if vehicle not in rule.vehicles or (rule.months and local.month not in rule.months):
        return False
    if rule.start_time is None or rule.end_time is None:
        return True
    now = local.time()
    if rule.start_time <= rule.end_time:
        return rule.start_time <= now < rule.end_time
    return now >= rule.start_time or now < rule.end_time  # the window passes midnight


def static_minutes(road: RoadInfo, vehicle: str) -> float:
    return road.length_km / (BASE_SPEED[road.road_class] * VEHICLE_SPEED[vehicle]) * 60


class IntelligenceEngine:
    def __init__(self, db: Session):
        self.db = db
        self.network = get_network(db)
        saved = db.get(AppSetting, "risk")
        self.config = saved.value if saved else risk.DEFAULT_RISK_CONFIG
        self._hazards: dict[int, Hazards] | None = None

    # ---- inputs ---------------------------------------------------------------------------

    @property
    def hazards(self) -> dict[int, Hazards]:
        if self._hazards is None:
            found: dict[int, Hazards] = {}
            for incident in traffic.active_incidents(self.db):
                found.setdefault(incident.road_id, Hazards()).incidents.append(incident)
            for report in community.approved(self.db):
                if report.road_id:
                    found.setdefault(report.road_id, Hazards()).reports.append(report)
            for report, species in wildlife.active_reports(self.db):
                if report.road_id:
                    found.setdefault(report.road_id, Hazards()).wildlife.append((report, species))
            self._hazards = found
        return self._hazards

    # ---- scoring one route ----------------------------------------------------------------------

    def assess(self, legs: list[Leg], vehicle: str, depart_at: datetime) -> dict:
        """Drives the route on paper: works out when you reach each segment and how risky it is then."""
        clock, km = depart_at, 0.0
        segments, alerts, reasons, sources = [], [], [], set()
        blocked = simulated = False
        for leg in legs:
            road, hazards = leg.road, self.hazards.get(leg.road.id, Hazards())
            closed, restriction = self._check_rules(road, vehicle, clock, alerts)
            for report in hazards.reports:
                if report.category == "closure":
                    closed = True
                    alerts.append(self._alert("closure", "critical", say("road_closed", road=road.name), road, report))
                else:
                    restriction = max(restriction, 50 if report.category in ("diversion", "restriction", "blockage") else 30)
                    alerts.append(self._alert("traffic", "warning", say("road_report", incident=INCIDENT[report.category],
                                                                        road=road.name), road, report))
            if closed:
                blocked, restriction = True, 100
            if road.coverage == "partial":
                alerts.append(self._alert("closure", "info", say("outside_coverage", road=road.name), road))
            occupancy = len(live_fleet.on_road(road.slug)) if road.ghat else 0

            pieces = road.segments[::-1] if leg.reverse else road.segments
            worst_weather: tuple[float, Weather] | None = None
            for from_m, to_m in pieces:
                middle, length_km = (from_m + to_m) / 2, (to_m - from_m) / 1000
                weather = weather_service.at(*road.line.at(middle), clock, ghat=bool(road.ghat))
                sources.add(weather.source)
                weather_score = risk.weather_risk(weather.rain_mm, weather.visibility_m, weather.wind_kmh,
                                                  road.road_class, vehicle)
                if worst_weather is None or weather_score > worst_weather[0]:
                    worst_weather = weather_score, weather

                jam, delay = traffic.typical_congestion(road, clock), 0.0
                for incident in hazards.incidents:
                    if from_m <= incident.chainage_m <= to_m:
                        jam, delay = max(jam, 40 + 20 * incident.severity), self._incident_delay(incident, clock)
                        simulated |= incident.is_simulated
                        alerts.append(self._alert("accident" if incident.kind == "accident" else "traffic", "warning",
                                                  traffic.alert_text(incident, road), road, incident))
                        if incident.kind == "closure":
                            blocked, restriction = True, 100

                components = {
                    "traffic": jam, "weather": weather_score, "restriction": float(restriction),
                    "wildlife": self._wildlife_risk(road, hazards, (from_m + to_m) / 2, clock, vehicle),
                    "ghat": self._ghat_risk(road, from_m, to_m, clock, vehicle, occupancy),
                }
                score = risk.combine(components, self.config)
                speed = (BASE_SPEED[road.road_class] * VEHICLE_SPEED[vehicle] * (1 - 0.45 * jam / 100)
                         * (1 - 0.35 * weather_score / 100))
                minutes = length_km / speed * 60 + delay
                segments.append({
                    "road": road.slug, "km_from": round(km, 1), "km_to": round(km + length_km, 1), "eta": clock.isoformat(),
                    "minutes": round(minutes, 1), "risk": round(score), "level": risk.level(score, self.config),
                    "parts": {k: round(v) for k, v in components.items()}, "weather": weather.dict(),
                    "road_class": road.road_class, "line": road.line.part(from_m, to_m, leg.reverse)})
                clock += timedelta(minutes=minutes)
                km += length_km

            self._add_road_alerts(road, hazards, worst_weather, alerts)
            simulated |= any(a["is_simulated"] for a in alerts) or worst_weather[1].source == "simulated"

        score = risk.route_risk([(s["risk"], s["minutes"]) for s in segments], self.config)
        totals = {name: sum(s["parts"][name] * s["minutes"] for s in segments) for name in risk.COMPONENTS}
        all_minutes = (clock - depart_at).total_seconds() / 60
        alerts = self._tidy(alerts)
        for road in dict.fromkeys(leg.road.name for leg in legs):
            reasons.append(road)
        return {
            "minutes": round(all_minutes), "km": round(km), "risk": round(score), "safety": 100 - round(score),
            "level": risk.level(score, self.config), "blocked": blocked, "depart_at": depart_at.isoformat(),
            "arrive_at": clock.isoformat(), "via": self._via(legs), "road_names": reasons,
            "road_slugs": [leg.road.slug for leg in legs], "segments": segments, "alerts": alerts,
            "parts": {k: round(v / max(all_minutes, 1)) for k, v in totals.items()},
            "ghats": [leg.road.ghat["name"] for leg in legs if leg.road.ghat],
            "forests": list({leg.road.forest["slug"]: leg.road.forest["name"] for leg in legs if leg.road.forest}.values()),
            "includes_simulated": simulated,
            "sources": {"weather": sorted(sources), "traffic": "typical_pattern",
                        "geometry": sorted({leg.road.geometry_source for leg in legs})}}

    def _check_rules(self, road: RoadInfo, vehicle: str, arrive: datetime, alerts: list) -> tuple[bool, int]:
        """Checks the rules at the time you ARRIVE at this road, not when you leave home."""
        closed, restriction, eta = False, 0, to_ist(arrive).strftime("%I:%M %p").lstrip("0")
        done = arrive + timedelta(minutes=static_minutes(road, vehicle))
        for rule in road.rules:
            text = pair(rule.text_en, rule.text_kn)
            timed = rule.start_time is not None
            if rule_applies(rule, vehicle, arrive):
                if rule.effect == "closed":
                    closed = True
                    message = (say("gate_closed", road=road.name, eta=eta, rule=text) if timed
                               else say("vehicle_banned", road=road.name, rule=text))
                    alerts.append(self._alert("closure", "critical", message, road, rule=rule))
                else:
                    restriction = max(restriction, 60)
                    alerts.append(self._alert("closure", "warning", say("road_restricted", road=road.name, rule=text), road,
                                              rule=rule))
            elif timed and rule_applies(rule, vehicle, done + timedelta(minutes=20)):
                restriction = max(restriction, 45)
                alerts.append(self._alert("closure", "warning", say("gate_tight", road=road.name, eta=eta, rule=text), road,
                                          rule=rule))
        return closed, restriction

    @staticmethod
    def _incident_delay(incident: TrafficIncident, arrive: datetime) -> float:
        """Half of the wait that is still likely when you get there. Zero if it should be over by then."""
        left = traffic.forecast(incident)["likely_min"] - (arrive - utcnow()).total_seconds() / 60
        return max(0.0, min(60.0, left * 0.5))

    @staticmethod
    def _wildlife_risk(road: RoadInfo, hazards: Hazards, chainage_m: float, moment: datetime, vehicle: str) -> float:
        score = risk.forest_risk(road.forest["base_risk"], moment, vehicle) if road.forest else 0.0
        for report, species in hazards.wildlife:
            if moment >= report.expires_at or abs(report.chainage_m - chainage_m) > 6000:
                continue
            life = (report.expires_at - report.seen_at).total_seconds() or 1
            age = min(1.0, max(0.0, (moment - report.seen_at).total_seconds() / life))
            score = max(score, risk.sighting_risk(species.risk, report.confidence, age))
        return score

    @staticmethod
    def _ghat_risk(road: RoadInfo, from_m: float, to_m: float, moment: datetime, vehicle: str, occupancy: int) -> float:
        if not road.ghat:
            return 0.0
        km = (to_m - from_m) / 1000
        here = [t for t in road.turns if from_m <= t.chainage_m < to_m]
        return risk.ghat_risk(len(here) / km, sum(t.severity == "hairpin" for t in here) / km, vehicle, moment, occupancy)

    def _add_road_alerts(self, road: RoadInfo, hazards: Hazards, worst: tuple[float, Weather] | None, alerts: list) -> None:
        if road.ghat:
            alerts.append(self._alert("ghat", "caution", say("ghat_route", ghat=road.ghat["name"], count=len(road.turns)), road))
        if road.forest:
            alerts.append(self._alert("wildlife", "caution", say("wildlife_forest", forest=road.forest["name"]), road))
        for report, species in hazards.wildlife:
            alerts.append(self._alert("wildlife", "critical" if report.status == "verified" else "caution",
                                      wildlife.alert_text(report, species, road), road, report))
        if worst:
            _, w = worst
            name, kind = road.ghat["name"] if road.ghat else road.name, condition(w)
            message = None
            if kind == "storm":
                message = "warning", say("weather_storm", road=name)
            elif kind == "heavy_rain":
                message = "warning", say("weather_heavy_rain", road=name, rain=round(w.rain_mm))
            elif kind == "fog":
                message = "warning", say("weather_fog", road=name, visibility=round(w.visibility_m, -2) or 50)
            elif kind == "rain" and w.rain_mm >= 1:
                message = "caution", say("weather_rain", road=name, rain=round(w.rain_mm, 1))
            elif w.wind_kmh >= 45:
                message = "caution", say("weather_wind", road=name, wind=round(w.wind_kmh))
            if message:
                alerts.append(self._alert("weather", message[0], message[1], road, source=w))

    @staticmethod
    def _alert(category: str, severity: str, text: dict, road: RoadInfo, source=None, rule: RoadRule | None = None) -> dict:
        alert = {"category": category, "severity": severity, "text": text, "road": road.slug,
                 "is_simulated": bool(getattr(source, "is_simulated", False)) or getattr(source, "source", "") == "simulated"}
        if rule:
            alert["source"] = {"name": rule.source_name, "url": rule.source_url, "verification": rule.verification,
                               "date": rule.source_date.isoformat() if rule.source_date else None}
        return alert

    @staticmethod
    def _tidy(alerts: list[dict]) -> list[dict]:
        """Removes repeats (the same rule on two neighbouring roads) and puts the most serious first."""
        seen, out = set(), []
        for alert in sorted(alerts, key=lambda a: SEVERITY_ORDER[a["severity"]]):
            rule = alert.get("source")
            key = (alert["category"], rule["name"], alert["severity"]) if rule else alert["text"]["body"]["en"]
            if key not in seen:
                seen.add(key)
                out.append(alert)
        return out

    def _via(self, legs: list[Leg]) -> list[dict]:
        """A few place names that tell this route apart from the others."""
        inner = [leg.road.start if leg.reverse else leg.road.end for leg in legs][:-1]
        towns = [self.network.places[p] for p in inner if self.network.places[p].selectable]
        step = max(1, len(towns) // 3)
        return [t.name for t in towns[::step][:3]] or [pair(legs[0].road.name)]

    # ---- finding routes ---------------------------------------------------------------------------

    def _paths(self, origin: str, destination: str, vehicle: str, limit: int) -> list[list[str]]:
        def cost(a, b, data):
            return static_minutes(data["road"], vehicle)
        try:
            found = list(islice(nx.shortest_simple_paths(self.network.graph, origin, destination, weight=cost), limit * 3))
        except nx.NetworkXNoPath as exc:
            raise AppError("no_route", "No road connection was found between these places.", 404) from exc
        times = [sum(static_minutes(leg.road, vehicle) for leg in self.network.legs(p)) for p in found]
        return [p for p, t in zip(found, times) if t <= times[0] * 1.9 + 20][:limit]

    def search(self, origin: str, destination: str, vehicle: str, depart_at: datetime, stops: list[str] = ()) -> dict:
        chain = [origin, *stops, destination]
        for slug in chain:
            self.network.place(slug)
        if any(a == b for a, b in zip(chain, chain[1:])):
            raise AppError("same_place", "Choose two different places.", 422)
        if len(chain) == 2:
            paths = self._paths(origin, destination, vehicle, MAX_CANDIDATES)
        else:  # with stops: combine the best few paths of each part
            parts = [self._paths(a, b, vehicle, 3) for a, b in zip(chain, chain[1:])]
            paths = [sum((p[1:] for p in combo[1:]), combo[0]) for combo in islice(product(*parts), MAX_CANDIDATES)]
        candidates = [self.network.legs(p) for p in paths]
        weather_service.prefetch([leg.road.line.at((a + b) / 2) for legs in candidates for leg in legs
                                  for a, b in leg.road.segments[::3]])
        options = self._different([self.assess(legs, vehicle, depart_at) for legs in candidates])
        self._label(options)
        return {"options": options, "all_blocked": all(o["blocked"] for o in options)}

    @staticmethod
    def _safest(options: list[dict]) -> dict:
        lowest = min(o["risk"] for o in options)
        return min((o for o in options if o["risk"] <= lowest + CLOSE_CALL), key=lambda o: o["minutes"])

    def _different(self, options: list[dict]) -> list[dict]:
        """Keeps routes that are really different, and at most two blocked ones (to explain why they are out)."""
        open_routes = sorted((o for o in options if not o["blocked"]), key=lambda o: o["minutes"])
        must_keep = [open_routes[0], self._safest(open_routes)] if open_routes else []
        chosen: list[dict] = []
        for option in must_keep + open_routes + [o for o in options if o["blocked"]]:
            if len(chosen) == MAX_OPTIONS:
                break
            if any(option is c for c in chosen):
                continue
            if any(option is m for m in must_keep) or not any(self._similar(option, c) for c in chosen):
                if sum(o["blocked"] for o in chosen) < 2:
                    chosen.append(option)
        return chosen

    @staticmethod
    def _similar(option: dict, other: dict) -> bool:
        if option["ghats"] and option["ghats"] == other["ghats"] and option["blocked"] == other["blocked"]:
            return True  # another way to the same ghat is not a real alternative
        shared = sum(s["km_to"] - s["km_from"] for s in option["segments"] if s["road"] in other["road_slugs"])
        return shared / option["km"] > 0.75

    def _label(self, options: list[dict]) -> None:
        """Marks the winner for each preference. A blocked route can never win."""
        for option in options:
            option["best_for"] = []
        usable = [o for o in options if not o["blocked"]]
        if not usable:
            return
        quickest = min(o["minutes"] for o in usable)
        lowest = min(o["risk"] for o in usable)
        safest = self._safest(usable)
        balance = {id(o): 0.5 * (o["minutes"] / quickest - 1) * 100 + 0.5 * (o["risk"] - lowest) for o in usable}
        min(usable, key=lambda o: o["minutes"])["best_for"].append("fastest")
        safest["best_for"].append("safest")
        min(usable, key=lambda o: balance[id(o)])["best_for"].append("balanced")
        for option in usable:
            option["extra_minutes"] = option["minutes"] - quickest

    def departures(self, road_slugs: list[str], origin: str, vehicle: str, depart_at: datetime) -> list[dict]:
        """The same route at other start times, to find a safer hour."""
        legs, here = [], origin
        for slug in road_slugs:
            road = self.network.road(slug)
            legs.append(Leg(road, reverse=road.start != here))
            here = road.start if road.start != here else road.end
        out, now = [], utcnow()
        for shift in range(-3, 9):
            start = depart_at + timedelta(hours=shift)
            if start < now - timedelta(minutes=30):
                continue
            a = self.assess(legs, vehicle, start)
            out.append({"depart_at": a["depart_at"], "arrive_at": a["arrive_at"], "minutes": a["minutes"], "risk": a["risk"],
                        "blocked": a["blocked"], "chosen": shift == 0})
        return out

    # ---- sending alerts only to people they matter to ------------------------------------------------

    def notify_travellers(self, road: RoadInfo, category: str, severity: str, text: dict, key: str,
                          is_simulated: bool = False) -> int:
        """Tells users whose current or upcoming trip uses this road. Nobody else."""
        now, sent = utcnow(), 0
        trips = self.db.scalars(select(Trip).where(Trip.status.in_(("planned", "active")), Trip.arrive_at > now,
                                                   Trip.depart_at < now + timedelta(hours=12)))
        for trip in {t.user_id: t for t in trips if road.slug in t.road_slugs}.values():
            user = self.db.get(User, trip.user_id)
            if user and notify(self.db, user, category, severity, text, f"road:{key}", 120, is_simulated):
                sent += 1
        return sent
