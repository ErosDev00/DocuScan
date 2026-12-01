from __future__ import annotations

import math
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.deps import current_user
from app.core.errors import AppError, request_lang
from app.core.i18n import translate
from app.core.ratelimit import check_rate
from app.core.runtime_settings import load_runtime_settings
from app.db.models import Document, PageText, ProcessingJob, User
from app.db.session import get_db
from app.documents import service
from app.documents.storage import LocalStorage, get_storage
from app.documents.validation import clean_folder, sanitize_filename
from app.schemas import (
    DocumentList,
    DocumentOut,
    DocumentPatch,
    ErrorInfo,
    PageMeta,
    PageOut,
    ReprocessIn,
    StatusOut,
)
from app.search.service import highlight_page
from app.workers.queue import enqueue_job

router = APIRouter(prefix="/documents", tags=["documents"])


def owned_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    """404 aussi bien pour un document inexistant que pour celui d'un autre utilisateur."""
    doc = db.query(Document).filter(Document.id == document_id, Document.owner_id == user.id).one_or_none()
    if doc is None:
        raise AppError(404, "DOCUMENT_NOT_FOUND")
    return doc


def _error_info(code: str | None, lang: str) -> ErrorInfo | None:
    return ErrorInfo(code=code, message=translate(code, lang)) if code else None


def serialize(db: Session, docs: list[Document], lang: str) -> list[DocumentOut]:
    ids = [d.id for d in docs]
    warnings: dict = {}
    last_error: dict = {}
    if ids:
        warnings = dict(
            db.query(PageText.document_id, func.count())
            .filter(PageText.document_id.in_(ids), PageText.warning.is_not(None))
            .group_by(PageText.document_id).all()
        )
        latest = (
            db.query(ProcessingJob.document_id, func.max(ProcessingJob.id))
            .filter(ProcessingJob.document_id.in_(ids)).group_by(ProcessingJob.document_id).all()
        )
        job_ids = [j for _, j in latest]
        for job in db.query(ProcessingJob).filter(ProcessingJob.id.in_(job_ids)).all():
            last_error[job.document_id] = job.error_code if job.status == "failed" else None
    return [
        DocumentOut(
            id=d.id, filename=d.filename, mime_type=d.mime_type, size_bytes=d.size_bytes, sha256=d.sha256,
            status=d.status, language=d.language, folder=d.folder, page_count=d.page_count,
            pages_done=d.pages_done, warnings=int(warnings.get(d.id, 0)),
            error=_error_info(last_error.get(d.id), lang) if d.status == "failed" else None,
            created_at=d.created_at, updated_at=d.updated_at,
        )
        for d in docs
    ]


_SORTS = {
    "created_desc": lambda: Document.created_at.desc(),
    "created_asc": lambda: Document.created_at.asc(),
    "name_asc": lambda: func.lower(Document.filename).asc(),
    "name_desc": lambda: func.lower(Document.filename).desc(),
    "size_desc": lambda: Document.size_bytes.desc(),
    "size_asc": lambda: Document.size_bytes.asc(),
    "status": lambda: case((Document.status == "failed", 0), (Document.status == "processing", 1),
                           (Document.status == "pending", 2), else_=3),
}


@router.get("", response_model=DocumentList)
def list_documents(
    request: Request,
    q: str | None = Query(None, max_length=200),
    status: Literal["pending", "processing", "completed", "failed"] | None = None,
    type: Literal["pdf", "image"] | None = None,
    folder: str | None = Query(None, max_length=80),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort: Literal["created_desc", "created_asc", "name_asc", "name_desc", "size_desc", "size_asc", "status"] = "created_desc",
    page: int = Query(1, ge=1, le=100_000),
    size: int = Query(20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document).filter(Document.owner_id == user.id)
    if q:
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.filter(Document.filename.ilike(f"%{escaped}%", escape="\\"))
    if status:
        query = query.filter(Document.status == status)
    if type == "pdf":
        query = query.filter(Document.mime_type == "application/pdf")
    elif type == "image":
        query = query.filter(Document.mime_type.like("image/%"))
    if folder:
        query = query.filter(Document.folder == folder)
    if date_from:
        query = query.filter(Document.created_at >= date_from)
    if date_to:
        query = query.filter(Document.created_at <= date_to)
    total = query.count()
    rows = query.order_by(_SORTS[sort](), Document.id).offset((page - 1) * size).limit(size).all()
    return DocumentList(items=serialize(db, rows, request_lang(request)), total=total, page=page, size=size,
                        pages=max(1, math.ceil(total / size)))


@router.post("", response_model=DocumentOut, status_code=201)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    language: str | None = Form(None),
    folder: str | None = Form(None),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
    storage: LocalStorage = Depends(get_storage),
):
    cfg = get_settings()
    check_rate(request, "upload", cfg.rate_upload, user_id=user.id)
    runtime = load_runtime_settings(db)
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > (runtime.max_upload_mb + 1) * 1024 * 1024:
        raise AppError(413, "FILE_TOO_LARGE", max_mb=runtime.max_upload_mb)
    document, job = service.create_document_from_upload(
        db, user, file, language=language, folder=folder, runtime=runtime, storage=storage
    )
    out = serialize(db, [document], request_lang(request))[0]  # statut « pending » renvoyé au client
    enqueue_job(job.id)
    return out


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, request: Request, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return serialize(db, [owned_document(db, user, document_id)], request_lang(request))[0]


@router.patch("/{document_id}", response_model=DocumentOut)
def patch_document(document_id: uuid.UUID, payload: DocumentPatch, request: Request,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned_document(db, user, document_id)
    fields = payload.model_fields_set
    if "folder" in fields:
        doc.folder = clean_folder(payload.folder)
    if "filename" in fields and payload.filename is not None:
        doc.filename = sanitize_filename(payload.filename)
    record_audit(db, "document.updated", actor_id=user.id, document_id=doc.id, fields=sorted(fields))
    db.commit()
    return serialize(db, [doc], request_lang(request))[0]


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db),
                    storage: LocalStorage = Depends(get_storage)):
    service.delete_document(db, owned_document(db, user, document_id), user, storage)
    return Response(status_code=204)


@router.get("/{document_id}/status", response_model=StatusOut)
def document_status(document_id: uuid.UUID, request: Request, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    doc = owned_document(db, user, document_id)
    lang = request_lang(request)
    job = (db.query(ProcessingJob).filter(ProcessingJob.document_id == doc.id)
           .order_by(ProcessingJob.id.desc()).first())
    total = doc.page_count
    percent = 100 if doc.status == "completed" else (int(doc.pages_done * 100 / total) if total else 0)
    warnings = db.query(PageText).filter(PageText.document_id == doc.id, PageText.warning.is_not(None)).count()
    return StatusOut(
        document_id=doc.id, status=doc.status, job_id=job.id if job else None,
        attempts=job.attempts if job else 0,
        progress={"pages_done": doc.pages_done, "page_count": total, "percent": percent},
        warnings=warnings, error=_error_info(job.error_code, lang) if job and doc.status == "failed" else None,
        started_at=job.started_at if job else None, finished_at=job.finished_at if job else None,
    )


@router.get("/{document_id}/pages", response_model=list[PageMeta])
def list_pages(document_id: uuid.UUID, request: Request, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    doc = owned_document(db, user, document_id)
    lang = request_lang(request)
    rows = (db.query(PageText.page_number, PageText.method, PageText.ocr_confidence, PageText.warning,
                     func.length(PageText.extracted_text))
            .filter(PageText.document_id == doc.id).order_by(PageText.page_number).all())
    return [PageMeta(page_number=n, method=m, ocr_confidence=c, warning=_error_info(w, lang), characters=ch or 0)
            for n, m, c, w, ch in rows]


@router.get("/{document_id}/pages/{page}", response_model=PageOut)
def get_page(document_id: uuid.UUID, page: int, request: Request, q: str | None = Query(None, max_length=200),
             user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned_document(db, user, document_id)
    row = db.query(PageText).filter(PageText.document_id == doc.id, PageText.page_number == page).one_or_none()
    if row is None:
        raise AppError(404, "PAGE_NOT_FOUND")
    highlighted = highlight_page(db, row.id, q.strip()) if q and q.strip() else None
    return PageOut(document_id=doc.id, page_number=row.page_number, page_count=doc.page_count,
                   text=row.extracted_text, highlighted=highlighted, method=row.method,
                   ocr_confidence=row.ocr_confidence, warning=_error_info(row.warning, request_lang(request)))


@router.get("/{document_id}/file")
def get_file(document_id: uuid.UUID, download: bool = False, user: User = Depends(current_user),
             db: Session = Depends(get_db), storage: LocalStorage = Depends(get_storage)):
    """Le fichier n'est servi qu'après contrôle d'accès ; le chemin disque n'est jamais exposé."""
    doc = owned_document(db, user, document_id)
    path = storage.path_for(doc.storage_key)
    if not path.is_file():
        raise AppError(404, "DOCUMENT_NOT_FOUND")
    return FileResponse(
        path, media_type=doc.mime_type, filename=doc.filename,
        content_disposition_type="attachment" if download else "inline",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.post("/{document_id}/reprocess", response_model=DocumentOut, status_code=202)
def reprocess(document_id: uuid.UUID, request: Request, payload: ReprocessIn | None = None,
              user: User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned_document(db, user, document_id)
    payload = payload or ReprocessIn()
    job = service.create_reprocess_job(db, doc, user, force_ocr=payload.force_ocr, language=payload.language,
                                       runtime=load_runtime_settings(db))
    out = serialize(db, [doc], request_lang(request))[0]
    enqueue_job(job.id)
    return out
