from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.common import Timestamped, one_of, point_column

WILDLIFE_STATUSES = ("unverified", "under_review", "verified", "expired", "rejected")
REPORT_CATEGORIES = ("construction", "diversion", "closure", "breakdown", "accident", "blockage",
                     "restriction", "hazard")
REPORT_STATUSES = ("pending", "approved", "rejected", "resolved", "expired")
INCIDENT_TYPES = ("congestion", "accident", "breakdown", "closure", "construction", "bottleneck")


class WildlifeSpecies(Base):
    __tablename__ = "wildlife_species"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name_en: Mapped[str] = mapped_column(String(40))
    name_kn: Mapped[str] = mapped_column(String(60))
    # Sensitive species are shown to the public only as "a large wild animal".
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False)
    ttl_minutes: Mapped[int]
    risk: Mapped[int]


class WildlifeReport(Timestamped, Base):
    __tablename__ = "wildlife_reports"
    __table_args__ = (one_of("status", WILDLIFE_STATUSES, "wildlife_reports"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    species_id: Mapped[int] = mapped_column(ForeignKey("wildlife_species.id"))
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    reporter_type: Mapped[str] = mapped_column(String(24))
    geom = point_column()  # exact spot: administrators only
    road_id: Mapped[int | None] = mapped_column(ForeignKey("roads.id", ondelete="SET NULL"), index=True)
    chainage_m: Mapped[float | None] = mapped_column(Float)
    heading: Mapped[str | None] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(16), default="unverified", index=True)
    confidence: Mapped[float] = mapped_column(Float)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)


class TrafficIncident(Timestamped, Base):
    __tablename__ = "traffic_incidents"
    __table_args__ = (one_of("kind", INCIDENT_TYPES, "traffic_incidents"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    road_id: Mapped[int] = mapped_column(ForeignKey("roads.id", ondelete="CASCADE"), index=True)
    chainage_m: Mapped[float] = mapped_column(Float)
    geom = point_column()
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[int] = mapped_column(default=2)  # 1 minor, 2 moderate, 3 major
    lanes_total: Mapped[int] = mapped_column(default=2)
    lanes_blocked: Mapped[int] = mapped_column(default=1)
    speed_kmh: Mapped[float] = mapped_column(Float, default=15)
    queue_m: Mapped[float] = mapped_column(Float, default=0)
    inflow_vph: Mapped[float] = mapped_column(Float, default=0)
    outflow_vph: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(10), default="active", index=True)  # active | cleared
    cleared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)


class WeatherRecord(Base):
    __tablename__ = "weather_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    geom = point_column()
    provider: Mapped[str] = mapped_column(String(16))  # open-meteo | sample | simulated
    forecast_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    temperature_c: Mapped[float] = mapped_column(Float)
    rain_mm: Mapped[float] = mapped_column(Float)
    wind_kmh: Mapped[float] = mapped_column(Float)
    visibility_m: Mapped[float] = mapped_column(Float)
    code: Mapped[int] = mapped_column(default=0)


class CommunityReport(Timestamped, Base):
    __tablename__ = "community_reports"
    __table_args__ = (one_of("category", REPORT_CATEGORIES, "community_reports"),
                      one_of("status", REPORT_STATUSES, "community_reports"))
    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    category: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(String(500))
    geom = point_column()
    road_id: Mapped[int | None] = mapped_column(ForeignKey("roads.id", ondelete="SET NULL"), index=True)
    chainage_m: Mapped[float | None] = mapped_column(Float)
    image_name: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)
    duplicate_of: Mapped[int | None] = mapped_column(ForeignKey("community_reports.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)


class VerificationRecord(Timestamped, Base):
    __tablename__ = "verification_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_type: Mapped[str] = mapped_column(String(12))  # wildlife | community
    report_id: Mapped[int] = mapped_column(index=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    from_status: Mapped[str] = mapped_column(String(16))
    to_status: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(String(300))
