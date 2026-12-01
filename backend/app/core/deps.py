"""Dépendances FastAPI : session, utilisateur courant, administrateur, CSRF."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import constant_time_equal, hash_token
from app.db.models import AuthSession, User
from app.db.session import get_db

SESSION_COOKIE = "docuscan_session"
CSRF_COOKIE = "docuscan_csrf"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_auth_session(request: Request, db: Session = Depends(get_db)) -> AuthSession:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise AppError(401, "NOT_AUTHENTICATED")
    session = db.query(AuthSession).filter(AuthSession.token_hash == hash_token(token)).one_or_none()
    if session is None or session.revoked_at is not None:
        raise AppError(401, "NOT_AUTHENTICATED")
    if session.expires_at <= datetime.now(UTC):
        raise AppError(401, "SESSION_EXPIRED")
    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise AppError(401, "NOT_AUTHENTICATED")
    if request.method in UNSAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not sent or not constant_time_equal(sent, session.csrf_token):
            raise AppError(403, "CSRF_FAILED")
    request.state.user_id = user.id
    return session


def current_user(session: AuthSession = Depends(get_auth_session), db: Session = Depends(get_db)) -> User:
    user = db.get(User, session.user_id)
    assert user is not None
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise AppError(403, "FORBIDDEN")
    return user


def origin_allowed(request: Request) -> bool:
    """Contrôle strict de l'origine pour les requêtes modifiantes envoyées par un navigateur."""
    origin = request.headers.get("origin")
    if not origin:
        return True  # clients non navigateur (curl, tests) : la protection CSRF par jeton s'applique
    origin = origin.rstrip("/")
    if origin in get_settings().origins:
        return True
    host = request.headers.get("host", "")
    return origin.split("://", 1)[-1] == host
