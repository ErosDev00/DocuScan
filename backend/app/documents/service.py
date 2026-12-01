"""Import et gestion des documents (cahier des charges 6.2)."""

from __future__ import annotations

import hashlib
import logging
import uuid
from pathlib import Path

import pymupdf
from fastapi import UploadFile
from PIL import Image
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import correlation_id_var
from app.core.runtime_settings import RuntimeSettings
from app.db.models import Document, ProcessingJob, User
from app.documents import validation as v
from app.documents.storage import LocalStorage
from app.ocr.engine import installed_languages, split_languages

log = logging.getLogger("docuscan.documents")
CHUNK = 1024 * 1024


def validate_language(lang: str | None, runtime: RuntimeSettings) -> str:
    value = (lang or runtime.default_ocr_language).strip().lower()
    parts = split_languages(value)
    allowed = set(runtime.ocr_languages) & set(installed_languages()) if installed_languages() else set(runtime.ocr_languages)
    if not parts or len(parts) > 3 or any(p not in allowed for p in parts):
        raise AppError(422, "LANGUAGE_NOT_ALLOWED")
    return "+".join(parts)


def user_quota_mb(user: User, runtime: RuntimeSettings) -> int:
    return user.quota_mb if user.quota_mb is not None else runtime.user_quota_mb


def used_bytes(db: Session, user_id: int) -> int:
    return int(db.query(func.coalesce(func.sum(Document.size_bytes), 0)).filter(Document.owner_id == user_id).scalar())


def _inspect_pdf(path: Path, runtime: RuntimeSettings) -> None:
    """Contrôles rapides à l'import. Un PDF qui ne s'ouvre pas est accepté ici et sera marqué en échec
    par le worker (statut visible et relançable) ; un PDF chiffré ou trop long est refusé tout de suite."""
    try:
        pymupdf.TOOLS.mupdf_display_errors(False)
        with pymupdf.open(path) as pdf:
            if pdf.needs_pass or pdf.is_encrypted:
                raise AppError(422, "PDF_ENCRYPTED")
            if pdf.page_count > runtime.max_pages:
                raise AppError(422, "TOO_MANY_PAGES", max_pages=runtime.max_pages)
    except AppError:
        raise
    except Exception:
        return


def _inspect_image(path: Path) -> None:
    Image.MAX_IMAGE_PIXELS = get_settings().max_image_pixels
    try:
        with Image.open(path) as img:
            if img.width * img.height > get_settings().max_image_pixels:
                raise AppError(422, "IMAGE_TOO_LARGE")
    except AppError:
        raise
    except Image.DecompressionBombError as exc:
        raise AppError(422, "IMAGE_TOO_LARGE") from exc
    except Exception:
        return  # image illisible : acceptée, le worker la marquera en échec avec un message clair


def create_document_from_upload(
    db: Session,
    user: User,
    upload: UploadFile,
    *,
    language: str | None,
    folder: str | None,
    runtime: RuntimeSettings,
    storage: LocalStorage,
) -> tuple[Document, ProcessingJob]:
    filename = v.sanitize_filename(upload.filename)
    ext = v.extension_of(filename)
    if ext not in v.ALLOWED_EXTENSIONS:
        raise AppError(415, "UNSUPPORTED_FILE_TYPE")
    max_bytes = runtime.max_upload_mb * 1024 * 1024
    if upload.size is not None and upload.size > max_bytes:
        raise AppError(413, "FILE_TOO_LARGE", max_mb=runtime.max_upload_mb)
    lang = validate_language(language, runtime)

    tmp = storage.tmp_dir / f"up-{uuid.uuid4().hex}"
    digest, size, head = hashlib.sha256(), 0, b""
    try:
        with tmp.open("wb") as out:
            while chunk := upload.file.read(CHUNK):
                size += len(chunk)
                if size > max_bytes:
                    raise AppError(413, "FILE_TOO_LARGE", max_mb=runtime.max_upload_mb)
                if len(head) < 1024:
                    head += chunk[: 1024 - len(head)]
                digest.update(chunk)
                out.write(chunk)
        if size == 0:
            raise AppError(422, "EMPTY_FILE")

        kind = v.sniff_kind(head)
        if kind is None:
            raise AppError(415, "UNSUPPORTED_FILE_TYPE")
        if kind != v.ALLOWED_EXTENSIONS[ext]:
            raise AppError(415, "FILE_TYPE_MISMATCH")
        if kind == "pdf":
            _inspect_pdf(tmp, runtime)
        else:
            _inspect_image(tmp)

        quota = user_quota_mb(user, runtime)
        if used_bytes(db, user.id) + size > quota * 1024 * 1024:
            raise AppError(413, "QUOTA_EXCEEDED", quota_mb=quota)

        sha = digest.hexdigest()
        if db.query(Document.id).filter(Document.owner_id == user.id, Document.sha256 == sha).first():
            raise AppError(409, "DUPLICATE_DOCUMENT")

        key = storage.new_key()
        storage.adopt(tmp, key)
        document = Document(
            owner_id=user.id, filename=filename, mime_type=v.MIME_BY_KIND[kind], size_bytes=size,
            sha256=sha, storage_key=key, status="pending", language=lang, folder=v.clean_folder(folder),
        )
        db.add(document)
        try:
            db.flush()
            job = ProcessingJob(document_id=document.id, status="queued", correlation_id=correlation_id_var.get())
            db.add(job)
            record_audit(db, "document.uploaded", actor_id=user.id, document_id=document.id,
                         size_bytes=size, mime_type=document.mime_type)
            db.commit()
        except IntegrityError as exc:  # course entre deux envois identiques
            db.rollback()
            storage.delete(key)
            raise AppError(409, "DUPLICATE_DOCUMENT") from exc
        return document, job
    finally:
        tmp.unlink(missing_ok=True)


def delete_document(db: Session, document: Document, actor: User, storage: LocalStorage) -> None:
    key, doc_id = document.storage_key, document.id
    db.delete(document)  # pages et tâches supprimées en cascade : plus d'accès ni de résultat de recherche
    record_audit(db, "document.deleted", actor_id=actor.id, document_id=doc_id)
    db.commit()
    storage.delete(key)


def create_reprocess_job(db: Session, document: Document, actor: User, *, force_ocr: bool,
                         language: str | None, runtime: RuntimeSettings) -> ProcessingJob:
    if language:
        document.language = validate_language(language, runtime)
    job = ProcessingJob(document_id=document.id, status="queued", force_ocr=force_ocr,
                        correlation_id=correlation_id_var.get())
    document.status = "pending"
    db.add(job)
    try:
        db.flush()
    except IntegrityError as exc:  # index unique partiel : une seule tâche active par document
        db.rollback()
        raise AppError(409, "JOB_ALREADY_ACTIVE") from exc
    record_audit(db, "document.reprocess_requested", actor_id=actor.id, document_id=document.id,
                 force_ocr=force_ocr)
    db.commit()
    return job
