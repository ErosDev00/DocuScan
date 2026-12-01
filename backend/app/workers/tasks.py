from __future__ import annotations

import logging
import time

from app.core.config import get_settings
from app.ocr.errors import RetryableJobError
from app.ocr.pipeline import process_job

log = logging.getLogger("docuscan.tasks")


def run_job(job_id: int) -> None:
    """Point d'entrée d'une tâche de traitement.

    En mode RQ, une RetryableJobError remonte à RQ qui replanifie la tentative (Retry + intervalles).
    Dans les autres modes, la nouvelle tentative est faite ici après une attente progressive.
    """
    cfg = get_settings()
    attempt = 0
    while True:
        try:
            process_job(job_id)
            return
        except RetryableJobError:
            if cfg.queue_mode == "rq":
                raise
            backoff = cfg.backoff_list or [0]
            delay = backoff[min(attempt, len(backoff) - 1)]
            attempt += 1
            log.info("job_retry_scheduled", extra={"job_id": job_id, "delay_s": delay})
            time.sleep(delay)
