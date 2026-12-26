"""The demonstration engine.

It only produces INPUTS: GPS fixes, reports, incidents and weather, all marked as
simulated. The normal services do the rest, so every alert you see in a demo was
worked out by the same code that would serve real vehicles.
"""
import asyncio
import logging
import random
import time
from dataclasses import dataclass
from datetime import timedelta

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.db import session_scope
from app.core.errors import AppError, not_found
from app.models import EmergencyEvent, TrafficIncident, User, WildlifeReport
from app.services import announce, emergency, gps, traffic, wildlife
from app.services.live import LiveVehicle, live_fleet
from app.services.messages import VEHICLE
from app.services.network import get_network
from app.services.realtime import hub
from app.services.weather import Override, Weather, weather_service
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ml.queue_model import LANE_CAPACITY, VEHICLE_SPACING_M
from simulation.scenarios import SCENARIOS, Scenario

log = logging.getLogger("navisense.simulation")
CODES = {"motorcycle": "MOT", "car": "CAR", "bus": "BUS", "truck": "TRK"}
WEATHER_KINDS = {
    "heavy_rain": Weather(21, 14, 28, 700, 65, "simulated"), "fog": Weather(17, 0, 6, 180, 45, "simulated"),
    "storm": Weather(22, 22, 58, 600, 95, "simulated"), "clear": Weather(25, 0, 8, 15000, 0, "simulated"),
}


@dataclass
class Mover:
    id: int  # negative, so it can never clash with a real vehicle
    pseudonym: str
    category: str
    road: str
    chainage_m: float
    direction: int
    speed_kmh: float
    current_kmh: float = 0


class Simulator:
    def __init__(self) -> None:
        self.status = "stopped"  # stopped | running | paused
        self.scenario: Scenario | None = None
        self.elapsed_s = 0.0
        self.time_scale = 1.0
        self.movers: dict[str, Mover] = {}
        self.advice: dict[str, dict] = {}
        self.queue_history: dict[int, list[dict]] = {}
        self._pending: list = []
        self._recovering: set[int] = set()
        self._rng = random.Random(11)
        self._last_touch = 0.0
        self._next_id = 0

    # ---- controls ---------------------------------------------------------------------------

    def start(self, db: Session, code: str) -> None:
        if code not in SCENARIOS:
            raise not_found("Scenario")
        self.stop(db)
        self.scenario, self.elapsed_s, self.status = SCENARIOS[code], 0.0, "running"
        self._pending = sorted(self.scenario.events, key=lambda e: e.at_s)
        for v in self.scenario.vehicles:
            start = v.start_m
            if v.bend_in_s is not None:
                start = self._demo_bend(db, v.road) - v.direction * v.speed_kmh / 3.6 * v.bend_in_s
            self.add_vehicle(db, v.category, v.road, start, v.direction, v.speed_kmh)
        self.touch()

    @staticmethod
    def _demo_bend(db: Session, road: str) -> float:
        """A sharp bend after a fairly open stretch, near a third of the way up."""
        info = get_network(db).road(road)
        turns, aim = info.turns, info.length_km * 1000 / 3
        lonely = [b for a, b in zip(turns, turns[1:]) if b.severity != "moderate" and b.chainage_m - a.chainage_m > 240]
        return min(lonely or turns, key=lambda t: abs(t.chainage_m - aim)).chainage_m

    def pause(self) -> None:
        self._need_active()
        self.status = "paused"
        self.touch()

    def resume(self) -> None:
        self._need_active()
        self.status = "running"
        self.touch()

    def stop(self, db: Session) -> None:
        """Removes everything the simulation created."""
        self.status, self.scenario, self.elapsed_s = "stopped", None, 0.0
        self.movers, self.advice, self.queue_history, self._pending = {}, {}, {}, []
        self._recovering.clear()
        self._next_id = 0
        live_fleet.clear_simulated()
        weather_service.overrides.clear()
        db.execute(delete(WildlifeReport).where(WildlifeReport.is_simulated))
        db.execute(delete(TrafficIncident).where(TrafficIncident.is_simulated))
        db.commit()
        hub.publish({"type": "changed", "what": "all"})
        hub.publish({"type": "simulation", "state": self.state()})
        gps.broadcast()

    def touch(self) -> None:
        self._last_touch = time.monotonic()
        hub.publish({"type": "simulation", "state": self.state()})

    def _need_active(self) -> None:
        if self.status == "stopped":
            raise AppError("simulation_stopped", "Start a scenario first.", 409)

    def add_vehicle(self, db: Session, category: str, road: str, chainage_m: float, direction: int, speed_kmh: float) -> Mover:
        if len(self.movers) >= 40:
            raise AppError("too_many", "The simulation can hold 40 vehicles.", 409)
        length = get_network(db).road(road).length_km * 1000
        self._next_id += 1
        mover = Mover(-self._next_id, f"SIM-{CODES[category]}-{self._next_id}", category, road,
                      min(max(chainage_m, 0), length), direction, speed_kmh)
        self.movers[mover.pseudonym] = mover
        if self.status == "stopped":
            self.status = "running"
        return mover

    def change_vehicle(self, pseudonym: str, speed_kmh: float | None = None, reverse: bool = False) -> Mover:
        mover = self.movers.get(pseudonym)
        if mover is None:
            raise not_found("Simulated vehicle")
        if speed_kmh is not None:
            mover.speed_kmh = speed_kmh
        if reverse:
            mover.direction *= -1
        self.touch()
        return mover

    # ---- events -------------------------------------------------------------------------------

    def trigger_wildlife(self, db: Session, species: str, road: str, chainage_m: float,
                         reporter: str = "administrator") -> WildlifeReport:
        lat, lon = get_network(db).road(road).line.at(chainage_m)
        report = wildlife.create(db, None, species, lat, lon, is_simulated=True, reporter_type=reporter,
                                 note="Created by the simulator")
        announce.new_wildlife(db, report)
        return report

    def trigger_incident(self, db: Session, road: str, chainage_m: float, **fields) -> TrafficIncident:
        incident = traffic.create(db, None, road, chainage_m, is_simulated=True,
                                  description="Created by the simulator", **fields)
        self.queue_history[incident.id] = []
        announce.new_incident(db, incident)
        return incident

    def clear_incident(self, db: Session) -> None:
        """Reopens the lanes. The queue then shrinks step by step, as on a real road."""
        for incident in db.scalars(select(TrafficIncident).where(TrafficIncident.is_simulated,
                                                                 TrafficIncident.status == "active")):
            incident.lanes_blocked = 0
            incident.outflow_vph = LANE_CAPACITY * incident.lanes_total * 0.9
            self._recovering.add(incident.id)
        db.commit()

    def trigger_weather(self, db: Session, road: str, kind: str) -> None:
        line = get_network(db).road(road)
        lat, lon = line.line.at(line.length_km * 500)
        weather_service.overrides.append(Override(lat, lon, max(15_000, line.length_km * 700), WEATHER_KINDS[kind],
                                                  utcnow() + timedelta(hours=12)))
        hub.publish({"type": "changed", "what": "weather"})

    def trigger_sos(self, db: Session, road: str, chainage_m: float) -> EmergencyEvent | None:
        user = db.scalar(select(User).where(User.email == "traveller@navisense.demo"))
        if user is None:
            raise AppError("no_demo_user", "This needs the demo accounts. Set DEMO_MODE=true and seed the database.", 409)
        lat, lon = get_network(db).road(road).line.at(chainage_m)
        return emergency.raise_sos(db, user, "breakdown", "Simulated breakdown", lat, lon, 12, is_demo=True)

    def _run_event(self, db: Session, action: str, args: dict) -> None:
        {"wildlife": self.trigger_wildlife, "incident": self.trigger_incident, "clear_incident": self.clear_incident,
         "weather": self.trigger_weather, "sos": self.trigger_sos}[action](db, **args)

    # ---- one step ---------------------------------------------------------------------------------

    def tick(self, seconds: float = 1.0) -> None:
        if self.status != "running":
            # Keep paused vehicles on the map; their data simply gets older, as it would in reality.
            return
        step = seconds * self.time_scale
        self.elapsed_s += step
        with session_scope() as db:
            while self._pending and self._pending[0].at_s <= self.elapsed_s:
                event = self._pending.pop(0)
                self._run_event(db, event.action, event.args)
            self._move(db, step)
            self._update_queues(db, step)
        gps.broadcast(self.advice)
        hub.publish({"type": "simulation", "state": self.state()})
        if time.monotonic() - self._last_touch > get_settings().simulation_idle_minutes * 60:
            with session_scope() as db:
                self.stop(db)

    def _move(self, db: Session, step: float) -> None:
        network, advice = get_network(db), {}
        for m in list(self.movers.values()):
            road = network.roads[m.road]
            # The driver follows the advice: half speed when a large vehicle is about to meet them.
            careful = (self.advice.get(m.pseudonym) or {}).get("severity") == "critical"
            m.current_kmh = m.speed_kmh * (0.5 if careful else 1.0)
            m.chainage_m += m.direction * m.current_kmh / 3.6 * step
            length = road.length_km * 1000
            if m.chainage_m <= 50 or m.chainage_m >= length - 50:  # turn round at the ends so the demo keeps going
                m.chainage_m = min(max(m.chainage_m, 50), length - 50)
                m.direction *= -1
            lat, lon = road.line.at(m.chainage_m)
            lat, lon = lat + self._rng.gauss(0, 2.5) / 110_574, lon + self._rng.gauss(0, 2.5) / 108_500  # GPS noise
            result = gps.ingest(db, LiveVehicle(m.id, m.pseudonym, m.category, lat, lon, m.current_kmh, 6, utcnow(),
                                                label=VEHICLE[m.category]["en"], is_simulated=True))
            if result:
                advice[m.pseudonym] = result
        self.advice = advice

    def _update_queues(self, db: Session, step: float) -> None:
        """One simulated second is one minute of queue time."""
        changed = False
        for incident in db.scalars(select(TrafficIncident).where(TrafficIncident.is_simulated,
                                                                 TrafficIncident.status == "active")):
            vehicles = incident.queue_m / VEHICLE_SPACING_M * incident.lanes_total
            vehicles = max(0.0, vehicles + (incident.inflow_vph - incident.outflow_vph) / 60 * step)
            incident.queue_m = vehicles * VEHICLE_SPACING_M / incident.lanes_total
            incident.speed_kmh = max(5, min(80, 60 - incident.queue_m / 40)) if incident.id in self._recovering else 12
            history = self.queue_history.setdefault(incident.id, [])
            forecast = traffic.forecast(incident)
            if incident.id in self._recovering:  # nothing left to clear: only the queue itself remains
                left = vehicles / max(60, incident.outflow_vph - incident.inflow_vph) * 60
                forecast |= {"low_min": round(left * 0.8), "likely_min": round(left), "high_min": round(left * 1.3) + 1}
            history.append({"minute": round(self.elapsed_s), "queue_m": round(incident.queue_m),
                            "low": forecast["low_min"], "high": forecast["high_min"]})
            del history[:-240]
            if incident.id in self._recovering and vehicles < 3:
                incident.status, incident.cleared_at = "cleared", utcnow()
            changed = True
        if changed:
            db.commit()
            if round(self.elapsed_s) % 3 == 0:
                hub.publish({"type": "changed", "what": "traffic"})

    def state(self) -> dict:
        return {"status": self.status, "scenario": self.scenario.code if self.scenario else None,
                "road": self.scenario.road if self.scenario else None, "elapsed_s": round(self.elapsed_s),
                "time_scale": self.time_scale,
                "vehicles": [{"id": m.pseudonym, "category": m.category, "road": m.road, "km": round(m.chainage_m / 1000, 2),
                              "direction": m.direction, "speed_kmh": m.speed_kmh, "current_kmh": round(m.current_kmh)}
                             for m in self.movers.values()]}

    async def run_forever(self) -> None:
        while True:
            began = time.monotonic()
            try:
                await asyncio.to_thread(self.tick)
            except Exception:  # one bad step must not end the demonstration
                log.exception("Simulation step failed")
            await asyncio.sleep(max(0.05, 1 - (time.monotonic() - began)))


simulator = Simulator()
