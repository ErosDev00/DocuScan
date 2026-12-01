from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import get_settings
from app.core.deps import current_user
from app.core.errors import request_lang
from app.core.i18n import translate
from app.core.runtime_settings import load_runtime_settings
from app.db.models import Document, PageText, ProcessingJob, User
from app.db.session import get_db
from app.documents.service import used_bytes, user_quota_mb
from app.ocr.engine import installed_languages
from app.workers.queue import redis_available

router = APIRouter(tags=["meta"])


@router.get("/health")
def health(response: Response, db: Session = Depends(get_db)):
    """État minimal des dépendances, sans aucun secret ni détail d'infrastructure."""
    cfg = get_settings()
    checks: dict[str, str] = {}
    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "error"
    checks["redis"] = ("ok" if redis_available() else "error") if cfg.queue_mode == "rq" else "not_used"
    checks["ocr_engine"] = "ok" if installed_languages() else "error"
    healthy = all(v in ("ok", "not_used") for v in checks.values())
    if checks["database"] == "error":
        response.status_code = 503
    return {"status": "ok" if healthy else "degraded", "version": __version__, "checks": checks}


@router.get("/config")
def public_config(db: Session = Depends(get_db)):
    """Configuration publique utile à l'interface (aucun secret)."""
    runtime = load_runtime_settings(db)
    installed = installed_languages()
    languages = [x for x in runtime.ocr_languages if not installed or x in installed]
    return {
        "max_upload_mb": runtime.max_upload_mb,
        "max_pages": runtime.max_pages,
        "accepted_extensions": [".pdf", ".png", ".jpg", ".jpeg"],
        "ocr_languages": languages,
        "default_ocr_language": runtime.default_ocr_language,
        "allow_registration": get_settings().allow_registration,
        "version": __version__,
    }


@router.get("/stats")
def my_stats(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    lang = request_lang(request)
    counts = dict(db.query(Document.status, func.count()).filter(Document.owner_id == user.id)
                  .group_by(Document.status).all())
    pages = db.query(func.count(PageText.id)).join(Document).filter(Document.owner_id == user.id).scalar()
    failed = (db.query(Document).filter(Document.owner_id == user.id, Document.status == "failed")
              .order_by(Document.updated_at.desc()).limit(5).all())
    runtime = load_runtime_settings(db)
    error_codes = {}
    for d in failed:
        job = (db.query(ProcessingJob).filter(ProcessingJob.document_id == d.id)
               .order_by(ProcessingJob.id.desc()).first())
        error_codes[d.id] = job.error_code if job else None
    return {
        "documents": {"total": sum(counts.values()), **{s: counts.get(s, 0) for s in
                                                        ("pending", "processing", "completed", "failed")}},
        "pages_indexed": int(pages or 0),
        "storage": {"used_bytes": used_bytes(db, user.id), "quota_mb": user_quota_mb(user, runtime)},
        "recent_failures": [
            {"id": str(d.id), "filename": d.filename, "updated_at": d.updated_at,
             "error": {"code": error_codes[d.id], "message": translate(error_codes[d.id], lang)}
             if error_codes[d.id] else None}
            for d in failed
        ],
    }


@router.get("/folders")
def folders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (db.query(Document.folder, func.count()).filter(Document.owner_id == user.id,
                                                          Document.folder.is_not(None))
            .group_by(Document.folder).order_by(Document.folder).all())
    return [{"name": n, "count": c} for n, c in rows]
