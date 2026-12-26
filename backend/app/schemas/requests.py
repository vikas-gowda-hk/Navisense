"""Request bodies. Pydantic checks every field before our code runs."""
from datetime import datetime, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator, model_validator

Lat = Annotated[float, Field(ge=-90, le=90)]
Lon = Annotated[float, Field(ge=-180, le=180)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")]
VehicleType = Literal["motorcycle", "car", "bus", "truck"]
Preference = Literal["fastest", "safest", "balanced"]
Language = Literal["en", "kn"]


def text(minimum: int, maximum: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---- accounts ----------------------------------------------------------------------------------

class NewPassword(Body):
    password: Annotated[str, Field(min_length=8, max_length=128)]

    @field_validator("password")
    @classmethod
    def strong_enough(cls, value: str) -> str:
        if not (any(c.isalpha() for c in value) and any(c.isdigit() for c in value)):
            raise ValueError("Use at least one letter and one number")
        return value


class Register(NewPassword):
    name: text(2, 80)
    email: EmailStr
    # Other roles are given by an administrator, never chosen by the user.
    role: Literal["traveller", "vehicle_contributor"] = "traveller"
    language: Language = "en"


class Login(Body):
    email: EmailStr
    password: Annotated[str, Field(max_length=128)]


class ForgotPassword(Body):
    email: EmailStr


class ResetPassword(NewPassword):
    token: Annotated[str, Field(min_length=20, max_length=100)]


class ChangePassword(NewPassword):
    current_password: Annotated[str, Field(max_length=128)]


class ProfileUpdate(Body):
    name: text(2, 80) | None = None
    language: Language | None = None
    gps_opt_in: bool | None = None


class Channels(Body):
    in_app: bool = True
    browser: bool = True
    voice: bool = True
    email: bool = False


class NotificationPrefs(Body):
    wildlife: Channels
    ghat: Channels
    weather: Channels
    traffic: Channels
    accident: Channels
    closure: Channels
    emergency: Channels


class VehicleIn(Body):
    label: text(1, 60)
    category: VehicleType


# ---- travel ------------------------------------------------------------------------------------

class GpsFix(Body):
    vehicle_id: int
    lat: Lat
    lon: Lon
    speed_kmh: Annotated[float, Field(ge=0, le=250)]
    accuracy_m: Annotated[float, Field(ge=0, le=5000)] = 20
    recorded_at: datetime


class RouteSearch(Body):
    origin: Slug
    destination: Slug
    stops: Annotated[list[Slug], Field(max_length=3)] = []
    vehicle: VehicleType = "car"
    depart_at: datetime | None = None


class PlanRequest(RouteSearch):
    depart_at: datetime
    preference: Preference = "balanced"


class ShareTrip(Body):
    hours: Annotated[int, Field(ge=1, le=48)] = 12


class TripLocation(Body):
    lat: Lat
    lon: Lon


# ---- reports -----------------------------------------------------------------------------------

class WildlifeIn(Body):
    species: text(2, 24)
    lat: Lat
    lon: Lon
    seen_at: datetime | None = None
    heading: Literal["crossing", "along_road", "away", "standing"] | None = None
    note: text(0, 300) | None = None


class ForecastIn(Body):
    incident: Literal["congestion", "accident", "breakdown", "closure", "construction", "bottleneck"] = "accident"
    severity: Annotated[int, Field(ge=1, le=3)] = 2
    lanes_total: Annotated[int, Field(ge=1, le=4)] = 2
    lanes_blocked: Annotated[int, Field(ge=0, le=4)] = 1
    queue_m: Annotated[float, Field(ge=0, le=10_000)] = 500
    inflow_vph: Annotated[float, Field(ge=0, le=8000)] = 1500
    outflow_vph: Annotated[float, Field(ge=0, le=8000)] = 900
    speed_kmh: Annotated[float, Field(ge=0, le=120)] = 12
    hour: Annotated[float, Field(ge=0, lt=24)] = 9
    is_weekend: bool = False
    rain_mm: Annotated[float, Field(ge=0, le=100)] = 0

    @model_validator(mode="after")
    def lanes(self):
        if self.lanes_blocked > self.lanes_total:
            raise ValueError("Blocked lanes cannot be more than total lanes")
        return self


# ---- emergency ---------------------------------------------------------------------------------

class ContactIn(Body):
    name: text(2, 80)
    relation: text(0, 40) | None = None
    email: EmailStr | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ]{7,18}$")] | None = None

    @model_validator(mode="after")
    def reachable(self):
        if not self.email and not self.phone:
            raise ValueError("Add an email address or a phone number")
        return self


class SosIn(Body):
    kind: Literal["sos", "accident", "breakdown", "medical", "wildlife"] = "sos"
    message: text(0, 300) | None = None
    lat: Lat | None = None
    lon: Lon | None = None
    accuracy_m: Annotated[float, Field(ge=0, le=100_000)] | None = None
    is_demo: bool = False


class CloseEvent(Body):
    status: Literal["resolved", "cancelled"]


# ---- administration ------------------------------------------------------------------------------

class ReviewWildlife(Body):
    status: Literal["under_review", "verified", "rejected", "expired"]
    note: text(0, 300) | None = None
    expires_in_minutes: Annotated[int, Field(ge=5, le=1440)] | None = None


class ReviewReport(Body):
    status: Literal["approved", "rejected", "resolved"]
    note: text(0, 300) | None = None
    expires_in_hours: Annotated[int, Field(ge=1, le=24 * 60)] | None = None


class SetRole(Body):
    role: Literal["traveller", "vehicle_contributor", "verified_reporter", "fleet_operator", "administrator"]
    company: text(2, 120) | None = None


class SetActive(Body):
    is_active: bool


Share = Annotated[float, Field(ge=0, le=1)]


class Strengths(Body):
    traffic: Share
    weather: Share
    wildlife: Share
    restriction: Share
    ghat: Share


class RiskLevels(Body):
    moderate: Annotated[int, Field(ge=1, le=98)]
    high: Annotated[int, Field(ge=2, le=99)]


class RiskConfig(Body):
    strengths: Strengths
    average_share: Share
    levels: RiskLevels

    @model_validator(mode="after")
    def order(self):
        if self.levels.moderate >= self.levels.high:
            raise ValueError("The moderate level must be lower than the high level")
        return self


class TurnIn(Body):
    chainage_m: Annotated[float, Field(ge=0)]
    severity: Literal["moderate", "sharp", "hairpin"]
    warn_m: Annotated[float, Field(ge=50, le=1000)] = 200


class TurnUpdate(Body):
    severity: Literal["moderate", "sharp", "hairpin"] | None = None
    warn_m: Annotated[float, Field(ge=50, le=1000)] | None = None
    is_active: bool | None = None


class SegmentSize(Body):
    size_m: Annotated[int, Field(ge=100, le=5000)]


class RuleUpdate(Body):
    is_active: bool | None = None
    start_time: time | None = None
    end_time: time | None = None
    verification: Literal["press_report", "needs_confirmation", "official"] | None = None
    checked_now: bool = False


class SpeciesUpdate(Body):
    ttl_minutes: Annotated[int, Field(ge=10, le=1440)] | None = None
    risk: Annotated[int, Field(ge=0, le=100)] | None = None
    is_sensitive: bool | None = None


class IncidentIn(Body):
    kind: Literal["congestion", "accident", "breakdown", "closure", "construction", "bottleneck"]
    road: Slug
    km: Annotated[float, Field(ge=0, le=300)]
    description: text(0, 300) | None = None
    severity: Annotated[int, Field(ge=1, le=3)] = 2
    lanes_total: Annotated[int, Field(ge=1, le=4)] = 2
    lanes_blocked: Annotated[int, Field(ge=0, le=4)] = 1
    queue_m: Annotated[float, Field(ge=0, le=10_000)] = 200
    inflow_vph: Annotated[float, Field(ge=0, le=8000)] = 1200
    outflow_vph: Annotated[float, Field(ge=0, le=8000)] = 800
    speed_kmh: Annotated[float, Field(ge=0, le=120)] = 15


# ---- simulation ----------------------------------------------------------------------------------

class SimStart(Body):
    scenario: text(1, 40)


class SimSpeed(Body):
    time_scale: Annotated[float, Field(ge=0.5, le=5)]


class SimVehicleIn(Body):
    category: VehicleType
    road: Slug
    km: Annotated[float, Field(ge=0, le=300)]
    direction: Literal[1, -1]
    speed_kmh: Annotated[float, Field(ge=0, le=120)]


class SimVehicleChange(Body):
    speed_kmh: Annotated[float, Field(ge=0, le=120)] | None = None
    reverse: bool = False


class SimWildlife(Body):
    species: text(2, 24) = "elephant"
    road: Slug
    km: Annotated[float, Field(ge=0, le=300)]
    verified: bool = True


class SimIncident(Body):
    road: Slug
    km: Annotated[float, Field(ge=0, le=300)]
    kind: Literal["congestion", "accident", "breakdown", "closure", "construction", "bottleneck"] = "accident"
    severity: Annotated[int, Field(ge=1, le=3)] = 2


class SimWeather(Body):
    road: Slug
    kind: Literal["heavy_rain", "fog", "storm", "clear"]
