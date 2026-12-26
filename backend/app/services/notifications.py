"""Central notification service: saves, avoids duplicates, then pushes to the user."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models import Notification, User
from app.models.operations import NOTIFICATION_CATEGORIES
from app.services import mailer
from app.services.realtime import hub

DEFAULT_CHANNELS = {"in_app": True, "browser": True, "voice": True, "email": False}
SEVERITIES = ("info", "caution", "warning", "critical")


def preferences(user: User) -> dict[str, dict[str, bool]]:
    saved = user.notification_prefs or {}
    return {category: DEFAULT_CHANNELS | saved.get(category, {}) for category in NOTIFICATION_CATEGORIES}


def as_dict(n: Notification) -> dict:
    return {"id": n.id, "category": n.category, "severity": n.severity, "is_simulated": n.is_simulated,
            "title": {"en": n.title_en, "kn": n.title_kn}, "body": {"en": n.body_en, "kn": n.body_kn},
            "created_at": n.created_at.isoformat(), "read": n.read_at is not None}


def notify(db: Session, user: User, category: str, severity: str, text: dict, dedupe_key: str,
           cooldown_minutes: float = 30, is_simulated: bool = False) -> Notification | None:
    """Returns None when the user switched the category off or already got this alert recently."""
    channels = preferences(user)[category]
    if category != "emergency" and not channels["in_app"]:
        return None
    now = utcnow()
    if db.scalar(select(Notification.id).where(
            Notification.user_id == user.id, Notification.dedupe_key == dedupe_key,
            Notification.created_at > now - timedelta(minutes=cooldown_minutes)).limit(1)):
        return None
    row = Notification(user_id=user.id, category=category, severity=severity, dedupe_key=dedupe_key[:120],
                       title_en=text["title"]["en"], title_kn=text["title"]["kn"], body_en=text["body"]["en"],
                       body_kn=text["body"]["kn"], is_simulated=is_simulated, created_at=now)
    db.add(row)
    db.commit()
    hub.publish({"type": "notification", "notification": as_dict(row),
                 "channels": {k: channels[k] for k in ("browser", "voice")}}, user_id=user.id)
    if channels["email"] and severity in ("warning", "critical") and not user.is_demo:
        lang = user.language
        label = "[SIMULATED] " if is_simulated else ""
        mailer.send_later(user.email, f"{label}{text['title'][lang]}", text["body"][lang])
    return row
