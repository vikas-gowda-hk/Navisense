from datetime import date, datetime, time

from geoalchemy2 import Geometry
from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.common import Timestamped, one_of, point_column

ROAD_CLASSES = ("expressway", "nh", "sh", "ghat", "forest")
RULE_EFFECTS = ("closed", "restricted")


class Place(Base):
    __tablename__ = "places"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name_en: Mapped[str] = mapped_column(String(80))
    name_kn: Mapped[str] = mapped_column(String(120))
    selectable: Mapped[bool] = mapped_column(Boolean, default=True)
    geom = point_column()


class GhatZone(Base):
    __tablename__ = "ghat_zones"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name_en: Mapped[str] = mapped_column(String(80))
    name_kn: Mapped[str] = mapped_column(String(120))


class ForestZone(Base):
    __tablename__ = "forest_zones"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name_en: Mapped[str] = mapped_column(String(80))
    name_kn: Mapped[str] = mapped_column(String(160))
    base_risk: Mapped[int] = mapped_column(default=50)  # an assumption, editable by admins


class Road(Base):
    """One stretch of road between two places: an edge of the route graph."""
    __tablename__ = "roads"
    __table_args__ = (one_of("road_class", ROAD_CLASSES, "roads"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    start_id: Mapped[int] = mapped_column(ForeignKey("places.id"), index=True)
    end_id: Mapped[int] = mapped_column(ForeignKey("places.id"), index=True)
    road_class: Mapped[str] = mapped_column(String(16))
    length_km: Mapped[float] = mapped_column(Float)
    ghat_id: Mapped[int | None] = mapped_column(ForeignKey("ghat_zones.id"), index=True)
    forest_id: Mapped[int | None] = mapped_column(ForeignKey("forest_zones.id"), index=True)
    coverage: Mapped[str] = mapped_column(String(10), default="full")  # "partial" outside Karnataka
    geometry_source: Mapped[str] = mapped_column(String(10), default="sample")  # sample | osm
    geom = mapped_column(Geometry("LINESTRING", srid=4326, spatial_index=True), nullable=False)


class RoadSegment(Base):
    """1 km pieces on ghats, 5 km in forests, 10 km elsewhere. Risk is calculated per segment."""
    __tablename__ = "road_segments"
    __table_args__ = (UniqueConstraint("road_id", "seq"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    road_id: Mapped[int] = mapped_column(ForeignKey("roads.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int]
    from_m: Mapped[float] = mapped_column(Float)
    to_m: Mapped[float] = mapped_column(Float)


class BlindTurn(Timestamped, Base):
    __tablename__ = "blind_turns"
    __table_args__ = (one_of("severity", ("moderate", "sharp", "hairpin"), "blind_turns"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    road_id: Mapped[int] = mapped_column(ForeignKey("roads.id", ondelete="CASCADE"), index=True)
    chainage_m: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(10))
    warn_m: Mapped[float] = mapped_column(Float, default=200)
    source: Mapped[str] = mapped_column(String(10), default="detected")  # detected | admin
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    geom = point_column()


class RoadRule(Timestamped, Base):
    """A closure or restriction that depends on vehicle type, time of day or month."""
    __tablename__ = "road_rules"
    __table_args__ = (one_of("effect", RULE_EFFECTS, "road_rules"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    road_id: Mapped[int] = mapped_column(ForeignKey("roads.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    vehicles: Mapped[list] = mapped_column(JSON)
    effect: Mapped[str] = mapped_column(String(12))
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    months: Mapped[list | None] = mapped_column(JSON)
    text_en: Mapped[str] = mapped_column(Text)
    text_kn: Mapped[str] = mapped_column(Text)
    source_name: Mapped[str] = mapped_column(String(120))
    source_url: Mapped[str | None] = mapped_column(Text)
    source_date: Mapped[date | None] = mapped_column(Date)
    verification: Mapped[str] = mapped_column(String(20))  # press_report | needs_confirmation | official
    last_checked: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
