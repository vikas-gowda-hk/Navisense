from datetime import datetime

from geoalchemy2 import Geometry
from geoalchemy2.shape import to_shape
from sqlalchemy import CheckConstraint, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

VEHICLE_CATEGORIES = ("motorcycle", "car", "bus", "truck")
ROLES = ("traveller", "vehicle_contributor", "verified_reporter", "fleet_operator", "administrator")


def one_of(column: str, values: tuple[str, ...], table: str) -> CheckConstraint:
    listed = ", ".join(f"'{value}'" for value in values)
    return CheckConstraint(f"{column} IN ({listed})", name=f"ck_{table}_{column}")


def point_column(nullable: bool = False):
    return mapped_column(Geometry("POINT", srid=4326, spatial_index=True), nullable=nullable)


def point(lat: float, lon: float) -> str:
    return f"SRID=4326;POINT({lon} {lat})"


def lat_lon(geom) -> tuple[float, float] | None:
    if geom is None:
        return None
    if isinstance(geom, str):  # not yet reloaded from the database
        lon, lat = geom.split("(")[1].rstrip(")").split()
        return float(lat), float(lon)
    shape = to_shape(geom)
    return shape.y, shape.x


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
