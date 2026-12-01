from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import CSRF_COOKIE, SESSION_COOKIE, get_auth_session
from app.core.errors import AppError
from app.core.ratelimit import check_rate
from app.core.security import (
    hash_password,
    hash_token,
    new_token,
    password_is_strong,
    password_needs_rehash,
    verify_password,
)
from app.db.models import AuthSession, User
from app.db.session import get_db
from app.schemas import LoginIn, RegisterIn, SessionOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, role=user.role, is_active=user.is_active,
                   quota_mb=user.quota_mb, created_at=user.created_at, last_login_at=user.last_login_at)


def _open_session(db: Session, user: User, response: Response) -> SessionOut:
    cfg = get_settings()
    token, csrf = new_token(), new_token()
    ttl = timedelta(hours=cfg.session_ttl_hours)
    db.add(AuthSession(user_id=user.id, token_hash=hash_token(token), csrf_token=csrf,
                       expires_at=datetime.now(UTC) + ttl))
    user.last_login_at = datetime.now(UTC)
    max_age = int(ttl.total_seconds())
    response.set_cookie(SESSION_COOKIE, token, max_age=max_age, httponly=True, secure=cfg.cookie_secure,
                        samesite=cfg.cookie_samesite, path="/")
    # Le jeton CSRF doit être lisible par le script de l'interface (double soumission) : pas HttpOnly.
    response.set_cookie(CSRF_COOKIE, csrf, max_age=max_age, httponly=False, secure=cfg.cookie_secure,
                        samesite=cfg.cookie_samesite, path="/")
    return SessionOut(user=_user_out(user), csrf_token=csrf)


@router.post("/register", response_model=SessionOut, status_code=201)
def register(payload: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    cfg = get_settings()
    if not cfg.allow_registration:
        raise AppError(403, "REGISTRATION_DISABLED")
    check_rate(request, "register", cfg.rate_register)
    if not password_is_strong(payload.password):
        raise AppError(422, "WEAK_PASSWORD", min=cfg.min_password_length)
    email = payload.email.strip().lower()
    if db.query(User.id).filter(User.email == email).first():
        raise AppError(409, "EMAIL_TAKEN")
    user = User(email=email, password_hash=hash_password(payload.password), role="user")
    db.add(user)
    db.flush()
    record_audit(db, "user.registered", actor_id=user.id)
    out = _open_session(db, user, response)
    db.commit()
    return out


@router.post("/login", response_model=SessionOut)
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    cfg = get_settings()
    check_rate(request, "login", cfg.rate_login)
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).one_or_none()
    ok = verify_password(payload.password, user.password_hash if user else None)
    if not ok or user is None or not user.is_active:
        # Même réponse, même durée de calcul : on ne révèle ni l'existence du compte ni son état.
        record_audit(db, "auth.login_failed", actor_id=None,
                     email_hash=hashlib.sha256(email.encode()).hexdigest()[:12])
        db.commit()
        raise AppError(401, "INVALID_CREDENTIALS")
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
    out = _open_session(db, user, response)
    record_audit(db, "auth.login", actor_id=user.id)
    db.commit()
    return out


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        session = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(token)).one_or_none()
        if session is not None and session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
            record_audit(db, "auth.logout", actor_id=session.user_id)
            db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@router.get("/me", response_model=SessionOut)
def me(session: AuthSession = Depends(get_auth_session), db: Session = Depends(get_db)):
    user = db.get(User, session.user_id)
    assert user is not None
    return SessionOut(user=_user_out(user), csrf_token=session.csrf_token)
