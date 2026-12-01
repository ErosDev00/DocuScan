from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.deps import admin_user
from app.core.errors import AppError, request_lang
from app.core.i18n import translate
from app.core.runtime_settings import load_runtime_settings, save_runtime_settings, validate_updates
from app.db.models import AuditEvent, AuthSession, Document, PageText, ProcessingJob, User
from app.db.session import get_db
from app.ocr.engine import installed_languages
from app.schemas import AdminUserPatch, SettingsOut, SettingsPatch
from app.workers.queue import queue_length

router = APIRouter(prefix="/admin", tags=["admin"])
# Séparation des rôles : l'administrateur gère comptes, limites et supervision ; il ne lit PAS le contenu
# ni les noms de fichiers des autres utilisateurs (aucune route d'administration ne les expose).


@router.get("/stats")
def admin_stats(request: Request, _: User = Depends(admin_user), db: Session = Depends(get_db)):
    lang = request_lang(request)
    since = datetime.now(UTC) - timedelta(days=7)
    by_status = dict(db.query(Document.status, func.count()).group_by(Document.status).all())
    durations = db.execute(
        text("SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY duration_ms), "
             "percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms), count(*) "
             "FROM processing_jobs WHERE status='completed' AND finished_at > :s"), {"s": since}).first()
    failures_by_code = dict(
        db.query(ProcessingJob.error_code, func.count())
        .filter(ProcessingJob.status == "failed", ProcessingJob.finished_at > since)
        .group_by(ProcessingJob.error_code).all()
    )
    recent = (db.query(ProcessingJob).filter(ProcessingJob.status == "failed")
              .order_by(ProcessingJob.finished_at.desc()).limit(10).all())
    return {
        "users": {"total": db.query(func.count(User.id)).scalar(),
                  "active": db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar()},
        "documents": {"total": sum(by_status.values()),
                      **{s: by_status.get(s, 0) for s in ("pending", "processing", "completed", "failed")}},
        "pages_indexed": db.query(func.count(PageText.id)).scalar(),
        "storage_bytes": int(db.query(func.coalesce(func.sum(Document.size_bytes), 0)).scalar()),
        "queue_length": queue_length(),
        "jobs_last_7_days": {
            "completed": int(durations[2] or 0),
            "median_ms": int(durations[0]) if durations[0] is not None else None,
            "p95_ms": int(durations[1]) if durations[1] is not None else None,
            "failures_by_code": failures_by_code,
        },
        "recent_failures": [
            {"job_id": j.id, "document_id": str(j.document_id), "attempts": j.attempts,
             "finished_at": j.finished_at, "error_code": j.error_code,
             "message": translate(j.error_code, lang) if j.error_code else None}
            for j in recent
        ],
    }


@router.get("/users")
def list_users(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    docs = {uid: (n, s) for uid, n, s in db.query(Document.owner_id, func.count(),
                                                  func.coalesce(func.sum(Document.size_bytes), 0))
            .group_by(Document.owner_id).all()}
    return [
        {"id": u.id, "email": u.email, "role": u.role, "is_active": u.is_active, "quota_mb": u.quota_mb,
         "created_at": u.created_at, "last_login_at": u.last_login_at,
         "documents": docs.get(u.id, (0, 0))[0], "storage_bytes": int(docs.get(u.id, (0, 0))[1])}
        for u in db.query(User).order_by(User.id).all()
    ]


@router.patch("/users/{user_id}")
def update_user(user_id: int, payload: AdminUserPatch, admin: User = Depends(admin_user),
                db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise AppError(404, "USER_NOT_FOUND")
    fields = payload.model_fields_set
    if target.id == admin.id and ({"is_active", "role"} & fields):
        raise AppError(409, "SELF_ACTION")
    changes: dict = {}
    losing_admin = (
        ("role" in fields and payload.role != "admin" and target.role == "admin")
        or ("is_active" in fields and payload.is_active is False and target.role == "admin")
    )
    if losing_admin:
        others = db.query(User).filter(User.role == "admin", User.is_active.is_(True), User.id != target.id).count()
        if others == 0:
            raise AppError(409, "LAST_ADMIN")
    if "is_active" in fields and payload.is_active is not None:
        target.is_active = payload.is_active
        changes["is_active"] = payload.is_active
        if not payload.is_active:  # le compte désactivé perd immédiatement ses sessions ouvertes
            db.query(AuthSession).filter(AuthSession.user_id == target.id, AuthSession.revoked_at.is_(None)) \
                .update({"revoked_at": datetime.now(UTC)})
    if "role" in fields and payload.role is not None:
        target.role = payload.role
        changes["role"] = payload.role
    if payload.clear_quota:
        target.quota_mb = None
        changes["quota_mb"] = None
    elif "quota_mb" in fields and payload.quota_mb is not None:
        target.quota_mb = payload.quota_mb
        changes["quota_mb"] = payload.quota_mb
    record_audit(db, "user.updated", actor_id=admin.id, target_user_id=target.id, **changes)
    db.commit()
    return {"id": target.id, "email": target.email, "role": target.role, "is_active": target.is_active,
            "quota_mb": target.quota_mb}


@router.get("/settings", response_model=SettingsOut)
def get_settings_route(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return load_runtime_settings(db).as_dict()


@router.patch("/settings", response_model=SettingsOut)
def patch_settings(payload: SettingsPatch, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    current = load_runtime_settings(db)
    clean = validate_updates(payload.model_dump(exclude_unset=True), set(installed_languages()) or
                             set(current.ocr_languages), current)
    updated = save_runtime_settings(db, clean)
    record_audit(db, "settings.updated", actor_id=admin.id, **clean)
    db.commit()
    return updated.as_dict()


@router.get("/audit")
def audit_log(
    event_type: str | None = Query(None, max_length=48),
    page: int = Query(1, ge=1, le=100_000),
    size: int = Query(25, ge=1, le=100),
    _: User = Depends(admin_user),
    db: Session = Depends(get_db),
):
    query = db.query(AuditEvent, User.email).outerjoin(User, User.id == AuditEvent.actor_id)
    if event_type:
        query = query.filter(AuditEvent.event_type == event_type)
    total = query.count()
    rows = query.order_by(AuditEvent.id.desc()).offset((page - 1) * size).limit(size).all()
    types = [t for (t,) in db.query(AuditEvent.event_type).distinct().order_by(AuditEvent.event_type).all()]
    return {
        "total": total, "page": page, "size": size, "pages": max(1, math.ceil(total / size)), "event_types": types,
        "items": [{"id": e.id, "event_type": e.event_type, "timestamp": e.timestamp, "actor": email,
                   "document_id": str(e.document_id) if e.document_id else None, "metadata": e.meta}
                  for e, email in rows],
    }
