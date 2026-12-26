import secrets

from fastapi import APIRouter
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, Db, RealAccount
from app.core.errors import AppError, not_found
from app.core.security import hash_password, verify_password
from app.models import User, Vehicle, VehiclePosition
from app.repositories import users
from app.schemas.requests import ChangePassword, NotificationPrefs, ProfileUpdate, VehicleIn
from app.services import audit
from app.services.live import live_fleet
from app.services.notifications import preferences

router = APIRouter(tags=["Users and vehicles"])
PREFIX = {"motorcycle": "MOT", "car": "CAR", "bus": "BUS", "truck": "TRK"}


def profile(user: User) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role_name, "language": user.language,
            "gps_opt_in": user.gps_opt_in, "is_demo": user.is_demo, "notification_prefs": preferences(user)}


def vehicle_view(v: Vehicle) -> dict:
    return {"id": v.id, "label": v.label, "category": v.category, "pseudonym": v.pseudonym}


@router.get("/users/me")
def me(user: CurrentUser):
    return profile(user)


@router.patch("/users/me")
def update_me(body: ProfileUpdate, user: CurrentUser, db: Db):
    for name, value in body.model_dump(exclude_none=True).items():
        setattr(user, name, value)
    if body.gps_opt_in is not None:
        audit.record(db, user, "privacy.gps_opt_in", f"user:{user.id}", on=body.gps_opt_in)
        if not body.gps_opt_in:
            for v in users.vehicles_of(db, user):
                live_fleet.remove(v.id)
    db.commit()
    return profile(user)


@router.put("/users/me/notification-preferences")
def update_preferences(body: NotificationPrefs, user: CurrentUser, db: Db):
    user.notification_prefs = body.model_dump()
    db.commit()
    return profile(user)


@router.post("/users/me/password", status_code=204, dependencies=[RealAccount])
def change_password(body: ChangePassword, user: CurrentUser, db: Db):
    if not verify_password(body.current_password, user.password_hash):
        raise AppError("wrong_password", "Your current password is wrong.", 400)
    user.password_hash = hash_password(body.password)
    audit.record(db, user, "auth.password_change", f"user:{user.id}")
    db.commit()


@router.delete("/users/me/gps-history", status_code=204)
def delete_gps_history(user: CurrentUser, db: Db):
    ids = select(Vehicle.id).where(Vehicle.owner_id == user.id)
    db.execute(delete(VehiclePosition).where(VehiclePosition.vehicle_id.in_(ids)))
    audit.record(db, user, "privacy.gps_history_deleted", f"user:{user.id}")
    db.commit()


@router.delete("/users/me", status_code=204, dependencies=[RealAccount])
def delete_account(user: CurrentUser, db: Db):
    if user.role_name == "administrator" and users.count_admins(db) <= 1:
        raise AppError("last_admin", "The last administrator cannot be deleted.", 409)
    for v in users.vehicles_of(db, user):
        live_fleet.remove(v.id)
    db.delete(user)  # vehicles, trips, contacts and notifications go with it
    db.commit()


@router.get("/vehicles")
def list_vehicles(user: CurrentUser, db: Db):
    return [vehicle_view(v) for v in users.vehicles_of(db, user)]


@router.post("/vehicles", status_code=201)
def add_vehicle(body: VehicleIn, user: CurrentUser, db: Db):
    if len(users.vehicles_of(db, user)) >= (200 if user.role_name == "fleet_operator" else 10):
        raise AppError("too_many", "You have reached the vehicle limit.", 409)
    fleet = users.fleet_of(db, user)
    vehicle = Vehicle(owner_id=user.id, fleet_id=fleet.id if fleet else None, label=body.label, category=body.category,
                      pseudonym=f"{PREFIX[body.category]}-{secrets.token_hex(3).upper()}")
    db.add(vehicle)
    db.commit()
    return vehicle_view(vehicle)


@router.patch("/vehicles/{vehicle_id}")
def edit_vehicle(vehicle_id: int, body: VehicleIn, user: CurrentUser, db: Db):
    vehicle = users.own_vehicle(db, user, vehicle_id)
    if vehicle is None:
        raise not_found("Vehicle")
    vehicle.label, vehicle.category = body.label, body.category
    db.commit()
    return vehicle_view(vehicle)


@router.delete("/vehicles/{vehicle_id}", status_code=204)
def delete_vehicle(vehicle_id: int, user: CurrentUser, db: Db):
    vehicle = users.own_vehicle(db, user, vehicle_id)
    if vehicle is None:
        raise not_found("Vehicle")
    live_fleet.remove(vehicle.id)
    db.delete(vehicle)
    db.commit()
