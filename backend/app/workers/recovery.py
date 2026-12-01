"""Reprise après redémarrage : les tâches interrompues sont remises en file ou marquées en échec explicite."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import get_settings
from app.db.models import Document, PageText, ProcessingJob

log = logging.getLogger("docuscan.recovery")


def recover_stale_jobs(session: Session, *, enqueue: bool = True) -> dict[str, int]:
    cfg = get_settings()
    limit = datetime.now(UTC) - timedelta(seconds=cfg.stale_job_seconds)
    counts = {"requeued": 0, "failed": 0, "reenqueued_waiting": 0}
    to_enqueue: list[int] = []

    running = (
        session.query(ProcessingJob)
        .filter(ProcessingJob.status == "running", ProcessingJob.heartbeat_at < limit)
        .with_for_update(skip_locked=True)
        .all()
    )
    for job in running:
        document = session.get(Document, job.document_id)
        if job.attempts < cfg.job_max_attempts:
            job.status = "queued"
            job.error_code = "WORKER_INTERRUPTED"
            counts["requeued"] += 1
            to_enqueue.append(job.id)
        else:
            job.status = "failed"
            job.error_code = "WORKER_INTERRUPTED"
            job.finished_at = datetime.now(UTC)
            if document is not None:
                session.query(PageText).filter(PageText.document_id == document.id).delete()
                document.status = "failed"
            record_audit(session, "document.processing_failed", document_id=job.document_id,
                         job_id=job.id, error_code="WORKER_INTERRUPTED", attempts=job.attempts)
            counts["failed"] += 1

    # Tâches « en attente » dont l'entrée a pu être perdue (Redis vidé...) : remise en file idempotente.
    waiting = (
        session.query(ProcessingJob)
        .filter(ProcessingJob.status == "queued", ProcessingJob.created_at < limit)
        .all()
    )
    for job in waiting:
        if job.id not in to_enqueue:
            to_enqueue.append(job.id)
            counts["reenqueued_waiting"] += 1
    session.commit()

    if enqueue:
        from app.workers.queue import enqueue_job

        for job_id in to_enqueue:
            enqueue_job(job_id)
    if any(counts.values()):
        log.warning("jobs_recovered", extra=counts)
    return counts
