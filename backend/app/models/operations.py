from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.common import VEHICLE_CATEGORIES, Timestamped, one_of, point_column

NOTIFICATION_CATEGORIES = ("wildlife", "ghat", "weather", "traffic", "accident", "closure", "emergency")


class Notification(Timestamped, Base):
    __tablename__ = "notifications"
    __table_args__ = (one_of("category", NOTIFICATION_CATEGORIES, "notifications"),
                      Index("ix_notifications_dedupe", "user_id", "dedupe_key", "created_at"))
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(12))
    severity: Mapped[str] = mapped_column(String(10))  # info | caution | warning | critical
    title_en: Mapped[str] = mapped_column(String(160))
    title_kn: Mapped[str] = mapped_column(String(240))
    body_en: Mapped[str] = mapped_column(Text)
    body_kn: Mapped[str] = mapped_column(Text)
    dedupe_key: Mapped[str] = mapped_column(String(120))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmergencyContact(Timestamped, Base):
    __tablename__ = "emergency_contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    relation: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(20))


class EmergencyEvent(Timestamped, Base):
    __tablename__ = "emergency_events"
    __table_args__ = (one_of("status", ("active", "resolved", "cancelled"), "emergency_events"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="sos")  # sos | accident | breakdown | medical | wildlife
    message: Mapped[str | None] = mapped_column(String(300))
    geom = point_column(nullable=True)  # empty when the user did not share a location
    accuracy_m: Mapped[float | None]
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(10), default="active")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deliveries: Mapped[list["EmergencyDelivery"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class EmergencyDelivery(Timestamped, Base):
    """What really happened when we tried to reach one contact."""
    __tablename__ = "emergency_deliveries"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("emergency_events.id", ondelete="CASCADE"), index=True)
    contact_name: Mapped[str] = mapped_column(String(80))
    channel: Mapped[str] = mapped_column(String(10), default="email")
    # sent | failed | not_configured | no_email | demo
    status: Mapped[str] = mapped_column(String(16))


class Trip(Timestamped, Base):
    __tablename__ = "trips"
    __table_args__ = (one_of("vehicle", VEHICLE_CATEGORIES, "trips"),
                      one_of("status", ("planned", "active", "completed", "cancelled"), "trips"))
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    origin: Mapped[str] = mapped_column(String(40))
    destination: Mapped[str] = mapped_column(String(40))
    stops: Mapped[list] = mapped_column(JSON, default=list)
    vehicle: Mapped[str] = mapped_column(String(16))
    preference: Mapped[str] = mapped_column(String(10))
    depart_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    arrive_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    road_slugs: Mapped[list] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10), default="planned", index=True)
    share_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    share_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_geom = point_column(nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Timestamped, Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    target: Mapped[str | None] = mapped_column(String(80))
    detail: Mapped[dict | None] = mapped_column(JSON)


class AppSetting(Base):
    """Values administrators can change without a new release, such as the risk weights."""
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
