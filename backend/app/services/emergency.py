"""SOS events. This module never claims that help is coming: it reports exactly what was sent to whom."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.errors import AppError, not_found
from app.models import EmergencyContact, EmergencyDelivery, EmergencyEvent, User
from app.models.common import lat_lon, point
from app.services import audit, mailer
from app.services.messages import say
from app.services.notifications import notify
from app.services.realtime import hub


def raise_sos(db: Session, user: User, kind: str = "sos", message: str | None = None, lat: float | None = None,
              lon: float | None = None, accuracy_m: float | None = None, is_demo: bool = False) -> EmergencyEvent:
    is_demo = is_demo or user.is_demo  # demo accounts can never send real emails
    event = EmergencyEvent(user_id=user.id, kind=kind, message=message, is_demo=is_demo, accuracy_m=accuracy_m,
                           geom=point(lat, lon) if lat is not None and lon is not None else None,
                           status="active", created_at=utcnow())
    db.add(event)
    db.flush()
    audit.record(db, user, "emergency.create", f"emergency:{event.id}", kind=kind, demo=is_demo)
    db.commit()  # the event is saved before we try to reach anyone

    contacts = list(db.scalars(select(EmergencyContact).where(EmergencyContact.user_id == user.id)))
    for contact in contacts:
        event.deliveries.append(EmergencyDelivery(contact_name=contact.name, channel="email",
                                                  status=_send(user, contact, event, is_demo)))
    db.commit()
    notify(db, user, "emergency", "critical", say("sos_created"), f"sos:{event.id}", 1, is_demo)
    hub.publish({"type": "changed", "what": "emergency"}, role="administrator")
    return event


def _send(user: User, contact: EmergencyContact, event: EmergencyEvent, is_demo: bool) -> str:
    if not contact.email:
        return "no_email"
    if is_demo:
        return "demo"
    place = lat_lon(event.geom)
    where = (f"https://www.openstreetmap.org/?mlat={place[0]:.5f}&mlon={place[1]:.5f}#map=16/{place[0]:.5f}/{place[1]:.5f}"
             if place else "The location was not shared.")
    return mailer.send(contact.email, f"SOS from {user.name}", (
        f"{user.name} pressed SOS in Navisense.\n\nType: {event.kind}\nMessage: {event.message or '-'}\nLocation: {where}\n\n"
        "Navisense has not contacted the police or an ambulance. Please call them first. "
        "In India the emergency number is 112."))


def close(db: Session, user: User, event_id: int, status: str) -> EmergencyEvent:
    event = db.get(EmergencyEvent, event_id)
    is_admin = user.role_name == "administrator" and (not user.is_demo or (event is not None and event.is_demo))
    if event is None or (event.user_id != user.id and not is_admin):
        raise not_found("Emergency event")
    if event.status != "active":
        raise AppError("already_closed", "This event is already closed.", 409)
    event.status, event.closed_at = status, utcnow()
    audit.record(db, user, "emergency.close", f"emergency:{event.id}", status=status)
    db.commit()
    hub.publish({"type": "changed", "what": "emergency"}, role="administrator")
    return event


def view(event: EmergencyEvent) -> dict:
    place = lat_lon(event.geom)
    return {"id": event.id, "kind": event.kind, "message": event.message, "lat": place[0] if place else None,
            "lon": place[1] if place else None, "accuracy_m": event.accuracy_m, "is_demo": event.is_demo,
            "status": event.status, "created_at": event.created_at.isoformat(),
            "closed_at": event.closed_at.isoformat() if event.closed_at else None,
            "deliveries": [{"contact": d.contact_name, "channel": d.channel, "status": d.status} for d in event.deliveries]}
