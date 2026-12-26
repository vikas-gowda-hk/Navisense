"""Weather for any point and hour, from the best source available.

Order: administrator simulation → Open-Meteo → sample climate. Every answer says
which one it came from.
"""
import logging
import math
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.clock import to_ist, utcnow
from app.core.config import get_settings
from app.models import WeatherRecord
from app.models.common import point
from app.services.geo import distance_m
from app.services.network import get_network

log = logging.getLogger("navisense.weather")
CACHE_SECONDS = 1800
RETRY_AFTER_SECONDS = 300
HOURLY_FIELDS = "temperature_2m,precipitation,wind_speed_10m,visibility,weather_code"


@dataclass
class Weather:
    temperature_c: float
    rain_mm: float  # in one hour
    wind_kmh: float
    visibility_m: float
    code: int  # WMO weather code
    source: str  # open-meteo | sample | simulated

    def dict(self) -> dict:
        return asdict(self) | {"condition": condition(self)}


def condition(w: Weather) -> str:
    if w.code >= 95:
        return "storm"
    if w.rain_mm >= 7:
        return "heavy_rain"
    if w.visibility_m < 1000:
        return "fog"
    if w.rain_mm >= 0.3:
        return "rain"
    return "cloudy" if w.code >= 2 else "clear"


@dataclass
class Override:
    """Weather set by an administrator in the simulator."""
    lat: float
    lon: float
    radius_m: float
    weather: Weather
    until: datetime


class WeatherService:
    def __init__(self) -> None:
        self.overrides: list[Override] = []
        self._cache: dict[tuple[float, float], tuple[float, dict[str, Weather]]] = {}
        self._offline_until = 0.0

    @staticmethod
    def _cell(lat: float, lon: float) -> tuple[float, float]:
        return round(lat * 5) / 5, round(lon * 5) / 5  # about 22 km: fewer calls, still local

    def prefetch(self, points: list[tuple[float, float]]) -> None:
        """Loads many places with one request."""
        settings, now = get_settings(), time.monotonic()
        if settings.weather_provider != "open-meteo" or now < self._offline_until:
            return
        cells = sorted({self._cell(*p) for p in points}
                       - {c for c, (at, _) in self._cache.items() if now - at < CACHE_SECONDS})
        for start in range(0, len(cells), 50):
            batch = cells[start:start + 50]
            try:
                response = httpx.get(settings.weather_api_url, timeout=6, params={
                    "latitude": ",".join(str(c[0]) for c in batch), "longitude": ",".join(str(c[1]) for c in batch),
                    "hourly": HOURLY_FIELDS, "forecast_days": 7, "timezone": "UTC"})
                response.raise_for_status()
                body = response.json()
                for cell, place in zip(batch, body if isinstance(body, list) else [body]):
                    self._cache[cell] = (now, self._parse(place["hourly"]))
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
                log.warning("Live weather is unavailable, using sample weather: %s", type(exc).__name__)
                self._offline_until = now + RETRY_AFTER_SECONDS
                return

    @staticmethod
    def _parse(hourly: dict) -> dict[str, Weather]:
        rows = zip(hourly["time"], hourly["temperature_2m"], hourly["precipitation"], hourly["wind_speed_10m"],
                   hourly["visibility"], hourly["weather_code"])
        return {t: Weather(temp, rain or 0, wind or 0, 24000 if vis is None else vis, code or 0, "open-meteo")
                for t, temp, rain, wind, vis, code in rows if temp is not None}

    def at(self, lat: float, lon: float, moment: datetime, ghat: bool = False) -> Weather:
        now = utcnow()
        self.overrides = [o for o in self.overrides if o.until > now]
        for o in self.overrides:
            if moment <= o.until and distance_m((lat, lon), (o.lat, o.lon)) <= o.radius_m:
                return o.weather
        cached = self._cache.get(self._cell(lat, lon))
        if cached:
            hour = (moment.astimezone(UTC) + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:00")
            if hour in cached[1]:
                return cached[1][hour]
        return sample_weather(lat, lon, moment, ghat)


def sample_weather(lat: float, lon: float, moment: datetime, ghat: bool = False) -> Weather:
    """A repeatable stand-in built from the usual Karnataka seasons. Not a forecast."""
    local = to_ist(moment)
    month, hour = local.month, local.hour
    # A fixed pseudo-random number for this place and day, so results do not jump around.
    noise = (math.sin(lat * 91.7 + lon * 47.3 + local.timetuple().tm_yday * 12.9) * 43758.5) % 1
    wet_side = lon < 75.9  # the Western Ghats and the coast
    rain = 0.0
    if month in (6, 7, 8, 9):
        rain = (3 + 10 * noise) if wet_side else (4 * noise if noise > 0.5 else 0)
    elif month in (5, 10, 11) and 14 <= hour <= 20:
        rain = 6 * noise if noise > 0.45 else 0
    visibility = 12000.0 if rain < 5 else 3500.0
    if ghat and (hour < 9 or hour >= 20) and month in (7, 8, 11, 12, 1):
        visibility = 400 + 900 * noise  # morning and night mist on the ghats
    warmth = {12: 21, 1: 21, 2: 24, 3: 27, 4: 29, 5: 28}.get(month, 25)
    temperature = warmth + 5 * math.sin((hour - 9) / 24 * 2 * math.pi) - (4 if ghat else 0)
    return Weather(round(temperature, 1), round(rain, 1), round(8 + 14 * noise, 1), round(visibility),
                   63 if rain > 0.3 else 1, "sample")


def record_history(db: Session) -> int:
    """Keeps one row per special road and hour for 30 days. Later this can train a better weather model."""
    now = utcnow()
    if db.scalar(select(WeatherRecord.id).where(WeatherRecord.fetched_at > now - timedelta(minutes=55)).limit(1)):
        return 0
    roads = [r for r in get_network(db).roads.values() if (r.ghat or r.forest) and r.coverage == "full"]
    middles = [(r, r.line.at(r.length_km * 500)) for r in roads]
    weather_service.prefetch([at for _, at in middles])
    for road, at in middles:
        w = weather_service.at(*at, now, ghat=bool(road.ghat))
        db.add(WeatherRecord(geom=point(*at), provider=w.source, forecast_for=now, fetched_at=now, temperature_c=w.temperature_c,
                             rain_mm=w.rain_mm, wind_kmh=w.wind_kmh, visibility_m=w.visibility_m, code=w.code))
    db.execute(delete(WeatherRecord).where(WeatherRecord.fetched_at < now - timedelta(days=30)))
    db.commit()
    return len(middles)


weather_service = WeatherService()
