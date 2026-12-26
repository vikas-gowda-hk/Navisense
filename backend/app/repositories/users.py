from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import FleetOperator, Role, User, Vehicle


def by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def role(db: Session, name: str) -> Role:
    return db.scalar(select(Role).where(Role.name == name))


def fleet_of(db: Session, user: User) -> FleetOperator | None:
    return db.scalar(select(FleetOperator).where(FleetOperator.user_id == user.id))


def vehicles_of(db: Session, user: User) -> list[Vehicle]:
    return list(db.scalars(select(Vehicle).where(Vehicle.owner_id == user.id).order_by(Vehicle.id)))


def own_vehicle(db: Session, user: User, vehicle_id: int) -> Vehicle | None:
    return db.scalar(select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.owner_id == user.id))


def search(db: Session, query: str, limit: int, offset: int, demo_only: bool = False) -> tuple[list[User], int]:
    statement = select(User).where(User.is_demo) if demo_only else select(User)
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
        statement = statement.where(User.name.ilike(f"%{escaped}%", escape="\\") | User.email.ilike(f"%{escaped}%", escape="\\"))
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    return list(db.scalars(statement.order_by(User.id).limit(limit).offset(offset))), total


def count_admins(db: Session) -> int:
    return db.scalar(select(func.count(User.id)).join(Role).where(Role.name == "administrator", User.is_active))
