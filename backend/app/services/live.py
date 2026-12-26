"""The latest known position of every participating vehicle, kept in memory."""
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock

from app.core.clock import utcnow

FRESH_S = 10      # newer than this: treat as live
STALE_S = 60      # between fresh and stale: "last seen"
FORGET_S = 180    # older than this: drop


@dataclass
class LiveVehicle:
    vehicle_id: int  # negative for simulated vehicles
    pseudonym: str
    category: str
    lat: float
    lon: float
    speed_kmh: float
    accuracy_m: float
    updated_at: datetime
    road: str | None = None
    chainage_m: float | None = None
    direction: int = 0  # +1 towards the end of the road (uphill on ghats), -1 back, 0 unknown
    in_ghat: bool = False
    owner_id: int | None = None
    fleet_id: int | None = None
    label: str | None = None
    is_simulated: bool = False
    trail: list[float] = field(default_factory=list)  # last few chainages, used to find the direction

    def age_s(self, now: datetime | None = None) -> float:
        return max(0.0, ((now or utcnow()) - self.updated_at).total_seconds())

    def public(self) -> dict:
        """What other road users may see: no owner, no label."""
        return {"id": self.pseudonym, "category": self.category, "lat": round(self.lat, 5), "lon": round(self.lon, 5),
                "speed_kmh": round(self.speed_kmh), "road": self.road, "direction": self.direction,
                "chainage_m": None if self.chainage_m is None else round(self.chainage_m),
                "age_s": round(self.age_s()), "is_simulated": self.is_simulated}


class LiveFleet:
    def __init__(self) -> None:
        self._vehicles: dict[int, LiveVehicle] = {}
        self._lock = Lock()

    def get(self, vehicle_id: int) -> LiveVehicle | None:
        return self._vehicles.get(vehicle_id)

    def put(self, vehicle: LiveVehicle) -> None:
        with self._lock:
            self._vehicles[vehicle.vehicle_id] = vehicle

    def remove(self, vehicle_id: int) -> None:
        with self._lock:
            self._vehicles.pop(vehicle_id, None)

    def all(self) -> list[LiveVehicle]:
        now = utcnow()
        with self._lock:
            self._vehicles = {k: v for k, v in self._vehicles.items() if v.age_s(now) <= FORGET_S}
            return list(self._vehicles.values())

    def on_road(self, road: str) -> list[LiveVehicle]:
        return [v for v in self.all() if v.road == road]

    def visible_to(self, user_id: int | None, role: str | None, fleet_id: int | None = None) -> list[LiveVehicle]:
        """Real vehicles are public only inside ghat zones, where sharing them prevents crashes."""
        return [v for v in self.all() if v.is_simulated or v.in_ghat or role == "administrator"
                or (user_id is not None and v.owner_id == user_id)
                or (fleet_id is not None and v.fleet_id == fleet_id)]

    def clear_simulated(self) -> None:
        with self._lock:
            self._vehicles = {k: v for k, v in self._vehicles.items() if not v.is_simulated}


live_fleet = LiveFleet()
