from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.common import VEHICLE_CATEGORIES, Timestamped, one_of, point_column


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(32), unique=True)


class User(Timestamped, Base):
    __tablename__ = "users"
    __table_args__ = (one_of("language", ("en", "kn"), "users"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    language: Mapped[str] = mapped_column(String(2), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    # Privacy: off until the user turns it on.
    gps_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    # {"wildlife": {"in_app": true, "email": false}, ...}
    notification_prefs: Mapped[dict] = mapped_column(JSON, default=dict)
    role: Mapped[Role] = relationship(lazy="joined")

    @property
    def role_name(self) -> str:
        return self.role.name


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"
    jti: Mapped[str] = mapped_column(String(32), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PasswordReset(Timestamped, Base):
    __tablename__ = "password_resets"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class FleetOperator(Timestamped, Base):
    __tablename__ = "fleet_operators"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    company: Mapped[str] = mapped_column(String(120))


class Vehicle(Timestamped, Base):
    __tablename__ = "vehicles"
    __table_args__ = (one_of("category", VEHICLE_CATEGORIES, "vehicles"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    fleet_id: Mapped[int | None] = mapped_column(ForeignKey("fleet_operators.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(60))  # a nickname; number plates are never asked for
    category: Mapped[str] = mapped_column(String(16))
    # The only identifier other road users ever see.
    pseudonym: Mapped[str] = mapped_column(String(16), unique=True)


class VehiclePosition(Base):
    __tablename__ = "vehicle_positions"
    __table_args__ = (Index("ix_positions_vehicle_time", "vehicle_id", "recorded_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"))
    geom = point_column()
    speed_kmh: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float] = mapped_column(Float)
    road_id: Mapped[int | None] = mapped_column(ForeignKey("roads.id", ondelete="SET NULL"))
    chainage_m: Mapped[float | None] = mapped_column(Float)
    direction: Mapped[int] = mapped_column(default=0)  # +1 uphill / a→b, -1 downhill / b→a, 0 unknown
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
