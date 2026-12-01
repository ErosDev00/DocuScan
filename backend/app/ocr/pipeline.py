"""Pipeline de traitement d'un document (cahier des charges, section 12.1).

Étapes : réservation de la tâche -> contrôle du fichier -> extraction native du texte des PDF ->
OCR des pages sans texte exploitable -> normalisation -> enregistrement page par page ->
mise à jour de l'index (colonne tsvector calculée par PostgreSQL) -> statut final.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pymupdf
from PIL import Image
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import Settings, get_settings
from app.db.models import Document, PageText, ProcessingJob
from app.db.session import session_scope
from app.documents.storage import LocalStorage
from app.ocr import engine
from app.ocr.errors import DocumentGone, JobError, PermanentJobError, RetryableJobError
from app.ocr.text import normalize_text

log = logging.getLogger("docuscan.pipeline")
pymupdf.TOOLS.mupdf_display_errors(False)


def _now() -> datetime:
    return datetime.now(UTC)


def _claim(session: Session, job_id: int) -> ProcessingJob | None:
    """Réserve la tâche de façon atomique : un doublon d'exécution (double mise en file) est ignoré."""
    row = session.execute(
        text(
            "UPDATE processing_jobs SET status='running', attempts=attempts+1, started_at=now(), "
            "heartbeat_at=now(), finished_at=NULL, error_code=NULL, error_message=NULL "
            "WHERE id=:id AND status='queued' RETURNING id"
        ),
        {"id": job_id},
    ).first()
    session.commit()
    return session.get(ProcessingJob, job_id) if row else None


def _heartbeat(session: Session, job: ProcessingJob, document: Document, done: int) -> None:
    job.heartbeat_at = _now()
    document.pages_done = done
    session.commit()


def _ensure_document_exists(session: Session, document_id: uuid.UUID) -> None:
    if session.execute(text("SELECT 1 FROM documents WHERE id=:i"), {"i": document_id}).first() is None:
        raise DocumentGone()


def _page_warning(text_value: str, confidence: float | None, cfg: Settings, was_ocr: bool) -> str | None:
    chars = len(text_value.strip())
    if chars == 0:
        return "EMPTY_PAGE"
    if chars < cfg.low_text_chars:
        return "LOW_TEXT"
    if was_ocr and confidence is not None and confidence < cfg.low_confidence:
        return "LOW_CONFIDENCE"
    return None


def _render_page(page: pymupdf.Page, dpi: int) -> Image.Image:
    rect = page.rect
    scale = min(dpi / 72.0, 6000.0 / max(rect.width, rect.height, 1.0))  # borne la taille de l'image rendue
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY, alpha=False)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def _verify_integrity(path: Path, expected_sha256: str) -> None:
    if not path.is_file():
        raise PermanentJobError("FILE_MISSING")
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected_sha256:
        raise PermanentJobError("FILE_INTEGRITY")


def _save_page(
    session: Session, document_id: uuid.UUID, number: int, text_value: str, conf: float | None,
    method: str, warning: str | None,
) -> None:
    session.add(
        PageText(
            document_id=document_id,
            page_number=number,
            extracted_text=text_value,
            ocr_confidence=conf,
            method=method,
            warning=warning,
        )
    )


def _process_pdf(session, job, document, path: Path, cfg: Settings, deadline: float, tmp: Path) -> dict:
    try:
        pdf = pymupdf.open(path)
    except Exception as exc:
        raise PermanentJobError("PDF_CORRUPTED", type(exc).__name__) from exc
    stats = {"native": 0, "ocr": 0, "failed": 0, "warnings": 0}
    try:
        if pdf.needs_pass or pdf.is_encrypted:
            raise PermanentJobError("PDF_ENCRYPTED")
        total = pdf.page_count
        if total <= 0:
            raise PermanentJobError("PDF_CORRUPTED", "no_pages")
        from app.core.runtime_settings import load_runtime_settings

        max_pages = load_runtime_settings(session).max_pages
        if total > max_pages:
            raise PermanentJobError("TOO_MANY_PAGES", str(total))
        document.page_count = total
        session.commit()
        needs_ocr_languages = False
        for index in range(total):
            if time.monotonic() > deadline:
                raise PermanentJobError("JOB_TIME_LIMIT")
            _ensure_document_exists(session, document.id)
            try:
                page = pdf.load_page(index)
                native = normalize_text(page.get_text("text"))
            except Exception as exc:
                raise PermanentJobError("PDF_CORRUPTED", type(exc).__name__) from exc

            use_native = len(native) >= cfg.min_native_text_chars and not job.force_ocr
            if use_native:
                _save_page(session, document.id, index + 1, native, None, "native",
                           _page_warning(native, None, cfg, False))
                stats["native"] += 1
            else:
                if not needs_ocr_languages:
                    engine.ensure_languages(document.language)
                    needs_ocr_languages = True
                try:
                    result = engine.recognize(
                        _render_page(page, cfg.ocr_dpi), document.language,
                        timeout=cfg.ocr_page_timeout, auto_rotate=cfg.ocr_auto_rotate,
                    )
                    ocr_text = normalize_text(result.text)
                    method, final_text, conf = "ocr", ocr_text, result.confidence
                    if len(native) > len(ocr_text):  # un peu de texte natif vaut mieux qu'un OCR plus pauvre
                        method, final_text, conf = "native", native, None
                    warning = _page_warning(final_text, conf, cfg, method == "ocr")
                    _save_page(session, document.id, index + 1, final_text, conf, method, warning)
                    stats["ocr" if method == "ocr" else "native"] += 1
                except Exception as exc:
                    log.warning("ocr_page_failed", extra={"job_id": job.id, "page": index + 1,
                                                        "exc_type": type(exc).__name__})
                    _save_page(session, document.id, index + 1, "", None, "ocr", "OCR_PAGE_FAILED")
                    stats["failed"] += 1
            _heartbeat(session, job, document, index + 1)
        if stats["failed"] == total:
            raise PermanentJobError("OCR_FAILED")
        return stats
    finally:
        pdf.close()


def _process_image(session, job, document, path: Path, cfg: Settings) -> dict:
    try:
        Image.MAX_IMAGE_PIXELS = cfg.max_image_pixels
        with Image.open(path) as img:
            img.load()
            image = img.copy()
    except Image.DecompressionBombError as exc:
        raise PermanentJobError("IMAGE_CORRUPTED", "decompression_bomb") from exc
    except Exception as exc:
        raise PermanentJobError("IMAGE_CORRUPTED", type(exc).__name__) from exc
    engine.ensure_languages(document.language)
    document.page_count = 1
    session.commit()
    try:
        result = engine.recognize(image, document.language, timeout=cfg.ocr_page_timeout,
                                  auto_rotate=cfg.ocr_auto_rotate)
    except Exception as exc:
        raise PermanentJobError("OCR_FAILED", type(exc).__name__) from exc
    final_text = normalize_text(result.text)
    _save_page(session, document.id, 1, final_text, result.confidence, "ocr",
               _page_warning(final_text, result.confidence, cfg, True))
    _heartbeat(session, job, document, 1)
    return {"native": 0, "ocr": 1, "failed": 0}


def _fail(session: Session, job: ProcessingJob, document: Document | None, err: JobError, started: float) -> None:
    session.rollback()
    if document is not None:
        session.query(PageText).filter(PageText.document_id == document.id).delete()
        document.status = "failed"
        document.pages_done = 0
    job.status = "failed"
    job.error_code = err.code
    job.error_message = err.detail
    job.finished_at = _now()
    job.duration_ms = int((time.monotonic() - started) * 1000)
    record_audit(session, "document.processing_failed", document_id=job.document_id,
                 job_id=job.id, error_code=err.code, attempts=job.attempts)
    session.commit()
    log.warning("job_failed", extra={"job_id": job.id, "error_code": err.code, "attempts": job.attempts})


def process_job(job_id: int, *, storage: LocalStorage | None = None) -> None:
    """Exécute une tâche. Lève RetryableJobError si une nouvelle tentative doit être planifiée."""
    cfg = get_settings()
    storage = storage or LocalStorage()
    started = time.monotonic()
    with session_scope() as session:
        job = _claim(session, job_id)
        if job is None:
            return  # déjà traitée ou en cours ailleurs
        document = session.get(Document, job.document_id)
        if document is None:
            return
        log.info("job_started", extra={"job_id": job.id, "attempt": job.attempts, "correlation": job.correlation_id})
        document.status = "processing"
        document.pages_done = 0
        document.page_count = None
        session.query(PageText).filter(PageText.document_id == document.id).delete()  # relance sans doublon
        session.commit()

        tmp_root = Path(tempfile.mkdtemp(prefix="job-", dir=storage.tmp_dir))
        try:
            path = storage.path_for(document.storage_key)
            _verify_integrity(path, document.sha256)
            deadline = started + cfg.job_max_seconds
            if document.mime_type == "application/pdf":
                stats = _process_pdf(session, job, document, path, cfg, deadline, tmp_root)
            else:
                stats = _process_image(session, job, document, path, cfg)
            warnings = session.query(PageText).filter(
                PageText.document_id == document.id, PageText.warning.is_not(None)
            ).count()
            document.status = "completed"
            job.status = "completed"
            job.finished_at = _now()
            job.duration_ms = int((time.monotonic() - started) * 1000)
            record_audit(session, "document.processed", document_id=document.id, job_id=job.id,
                         pages=document.page_count, native_pages=stats["native"], ocr_pages=stats["ocr"],
                         failed_pages=stats["failed"], warnings=warnings, duration_ms=job.duration_ms)
            session.commit()
            log.info("job_completed", extra={"job_id": job.id, "duration_ms": job.duration_ms,
                                             "pages": document.page_count})
        except DocumentGone:
            session.rollback()
            log.info("job_aborted_document_deleted", extra={"job_id": job_id})
        except PermanentJobError as err:
            _fail(session, job, document, err, started)
        except Exception as exc:  # erreur imprévue : on suppose qu'elle peut être temporaire
            session.rollback()
            err = RetryableJobError("UNEXPECTED_ERROR", type(exc).__name__)
            log.error("job_unexpected_error", exc_info=exc, extra={"job_id": job_id})
            job = session.get(ProcessingJob, job_id)
            document = session.get(Document, job.document_id) if job else None
            if job is None or job.attempts >= cfg.job_max_attempts:
                if job is not None:
                    _fail(session, job, document, err, started)
                return
            job.status = "queued"
            job.error_code = err.code
            job.error_message = err.detail
            session.commit()
            raise err from exc
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)
