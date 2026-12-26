"""Dependencies shared by the routers: the database session and who is calling."""
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.models import RevokedToken, User

bearer = HTTPBearer(auto_error=False)
Db = Annotated[Session, Depends(get_db)]


def user_from_token(db: Session, token: str) -> User:
    claims = decode_token(token)
    if db.get(RevokedToken, claims["jti"]):
        raise AppError("invalid_token", "You are logged out. Log in again.", 401)
    user = db.get(User, int(claims["sub"]))
    if user is None or not user.is_active:
        raise AppError("invalid_token", "This account is not active.", 401)
    return user


def current_user(db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if credentials is None:
        raise AppError("login_required", "Log in to continue.", 401)
    return user_from_token(db, credentials.credentials)


def optional_user(db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User | None:
    if credentials is None:
        return None
    try:
        return user_from_token(db, credentials.credentials)
    except AppError:
        return None


CurrentUser = Annotated[User, Depends(current_user)]
MaybeUser = Annotated[User | None, Depends(optional_user)]


def allow(*roles: str):
    """The role is read from the database, so a changed role works at once, even with an old token."""
    def check(user: CurrentUser) -> User:
        if user.role_name not in roles:
            raise AppError("forbidden", "Your role does not allow this.", 403)
        return user
    return check


Admin = Annotated[User, Depends(allow("administrator"))]
FleetUser = Annotated[User, Depends(allow("fleet_operator"))]


def no_demo(request: Request, user: CurrentUser) -> User:
    """Shared demo accounts must stay usable for the next visitor."""
    if user.is_demo:
        raise AppError("demo_account", "Demo accounts cannot change this. Create your own account to try it.", 403)
    return user


RealAccount = Depends(no_demo)


def protect_settings(user: CurrentUser) -> User:
    """On a public demo site, strangers share the demo administrator. They may look at the settings, not change them."""
    if user.is_demo and get_settings().is_production:
        raise AppError("demo_account", "Demo accounts cannot change this. Create your own account to try it.", 403)
    return user


ProtectedSettings = Depends(protect_settings)
