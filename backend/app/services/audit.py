from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(db: Session, actor: User | None, action: str, target: str | None = None, **detail) -> None:
    """Adds an audit entry to the current transaction. Never put passwords or exact locations in `detail`."""
    db.add(AuditLog(actor_id=actor.id if actor else None, action=action, target=target, detail=detail or None))
