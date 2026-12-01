"""Point d'entrée du worker : reprise des tâches interrompues, puis écoute de la file RQ."""

from __future__ import annotations

import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import session_scope
from app.workers.queue import redis_connection
from app.workers.recovery import recover_stale_jobs


def main() -> None:
    from rq import Queue, Worker

    cfg = get_settings()
    configure_logging(cfg.log_level)
    log = logging.getLogger("docuscan.worker")
    with session_scope() as session:
        recover_stale_jobs(session)
    queue = Queue(cfg.queue_name, connection=redis_connection())
    log.info("worker_started", extra={"queue": cfg.queue_name})
    Worker([queue], connection=queue.connection).work(with_scheduler=True)


if __name__ == "__main__":
    main()
