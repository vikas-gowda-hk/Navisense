import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, bearer
from app.api.users import profile
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.ratelimit import rate_limit
from app.core.security import create_access_token, decode_token, hash_password, hash_token, new_secret_token, verify_password
from app.models import PasswordReset, RevokedToken, User
from app.repositories import users
from app.schemas.requests import ForgotPassword, Login, Register, ResetPassword
from app.services import audit, mailer

router = APIRouter(prefix="/auth", tags=["Authentication"])
log = logging.getLogger("navisense.auth")
_DUMMY_HASH = hash_password("not-a-real-password")


def _session(user: User) -> dict:
    return {"token": create_access_token(user.id, user.role_name), "user": profile(user)}


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("register", 10, 600))])
def register(body: Register, db: Db):
    if users.by_email(db, body.email):
        raise AppError("email_taken", "An account with this email already exists.", 409)
    user = User(name=body.name, email=body.email.lower(), password_hash=hash_password(body.password),
                role=users.role(db, body.role), language=body.language, notification_prefs={})
    db.add(user)
    db.flush()
    audit.record(db, user, "auth.register", f"user:{user.id}")
    db.commit()
    return _session(user)


@router.post("/login", dependencies=[Depends(rate_limit("login", 10, 60))])
def login(body: Login, db: Db):
    user = users.by_email(db, body.email)
    # Always check a hash, so the answer takes equally long whether or not the email exists.
    correct = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not correct:
        raise AppError("wrong_login", "The email or password is wrong.", 401)
    if not user.is_active:
        raise AppError("account_disabled", "This account has been disabled.", 403)
    audit.record(db, user, "auth.login", f"user:{user.id}")
    db.commit()
    return _session(user)


@router.post("/logout", status_code=204)
def logout(user: CurrentUser, db: Db, credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]):
    claims = decode_token(credentials.credentials)
    db.add(RevokedToken(jti=claims["jti"], expires_at=datetime.fromtimestamp(claims["exp"], UTC)))
    db.commit()


@router.post("/forgot-password", dependencies=[Depends(rate_limit("forgot", 5, 600))])
def forgot_password(body: ForgotPassword, db: Db):
    user = users.by_email(db, body.email)
    if user and user.is_active and not user.is_demo:
        token, hashed = new_secret_token()
        db.add(PasswordReset(user_id=user.id, token_hash=hashed, expires_at=utcnow() + timedelta(minutes=30)))
        db.commit()
        link = f"{get_settings().frontend_url}/reset-password?token={token}"
        if mailer.is_configured():
            mailer.send_later(user.email, "Reset your Navisense password", f"Open this link within 30 minutes:\n{link}")
        elif not get_settings().is_production:
            log.warning("SMTP is not configured. Password reset link (development only): %s", link)
    # The same answer in every case, so nobody can test which emails have accounts.
    return {"email_configured": mailer.is_configured()}


@router.post("/reset-password", status_code=204, dependencies=[Depends(rate_limit("reset", 10, 600))])
def reset_password(body: ResetPassword, db: Db):
    row = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == hash_token(body.token),
                                                PasswordReset.used.is_(False), PasswordReset.expires_at > utcnow()))
    if row is None:
        raise AppError("bad_reset_link", "This link is wrong or has expired. Ask for a new one.", 400)
    user = db.get(User, row.user_id)
    user.password_hash, row.used = hash_password(body.password), True
    audit.record(db, user, "auth.password_reset", f"user:{user.id}")
    db.commit()


@router.get("/demo-accounts")
def demo_accounts(db: Db):
    """Empty unless DEMO_MODE is on."""
    if not get_settings().demo_mode:
        return []
    from database.seed_db import DEMO_PASSWORD
    return [{"email": u.email, "role": u.role_name, "password": DEMO_PASSWORD}
            for u in db.scalars(select(User).where(User.is_demo).order_by(User.id))]
