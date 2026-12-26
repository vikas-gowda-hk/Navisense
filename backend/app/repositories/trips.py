from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.security import hash_token
from app.models import Trip, User


def of_user(db: Session, user: User, limit: int = 50) -> list[Trip]:
    return list(db.scalars(select(Trip).where(Trip.user_id == user.id).order_by(Trip.created_at.desc()).limit(limit)))


def own(db: Session, user: User, trip_id: int) -> Trip | None:
    return db.scalar(select(Trip).where(Trip.id == trip_id, Trip.user_id == user.id))


def by_share_token(db: Session, token: str) -> Trip | None:
    return db.scalar(select(Trip).where(Trip.share_token_hash == hash_token(token), Trip.share_expires_at > utcnow()))
