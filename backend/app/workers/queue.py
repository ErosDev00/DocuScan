"""File d'attente : Redis + RQ en production ; threads (dev sans worker) ou exécution directe (tests)."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from app.core.config import get_settings

log = logging.getLogger("docuscan.queue")
_executor: ThreadPoolExecutor | None = None


def redis_connection():
    from redis import Redis

    return Redis.from_url(get_settings().redis_url)


def enqueue_job(job_id: int) -> None:
    from app.workers.tasks import run_job

    cfg = get_settings()
    if cfg.queue_mode == "sync":
        run_job(job_id)
    elif cfg.queue_mode == "thread":
        global _executor
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=cfg.thread_workers, thread_name_prefix="docuscan-job")
        _executor.submit(run_job, job_id)
    else:
        from rq import Queue, Retry

        retries = max(cfg.job_max_attempts - 1, 0)
        backoff = cfg.backoff_list or [10]
        queue = Queue(cfg.queue_name, connection=redis_connection())
        queue.enqueue(
            "app.workers.tasks.run_job",
            job_id,
            job_timeout=cfg.job_max_seconds + 120,
            result_ttl=60,
            failure_ttl=86400,
            retry=Retry(max=retries, interval=[backoff[min(i, len(backoff) - 1)] for i in range(retries)])
            if retries
            else None,
        )
    log.info("job_enqueued", extra={"job_id": job_id, "mode": cfg.queue_mode})


def queue_length() -> int | None:
    """Longueur de la file RQ (None si indisponible ou si le mode n'utilise pas Redis)."""
    cfg = get_settings()
    if cfg.queue_mode != "rq":
        return None
    try:
        from rq import Queue

        return len(Queue(cfg.queue_name, connection=redis_connection()))
    except Exception:
        return None


def redis_available() -> bool:
    try:
        return bool(redis_connection().ping())
    except Exception:
        return False
