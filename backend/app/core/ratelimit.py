"""Limitation de débit en mémoire (fenêtre glissante).

Limite connue : l'état est local au processus. Avec plusieurs instances de l'API, utiliser
un compteur partagé (Redis) ou la limitation du reverse proxy. Voir docs/limitations.md.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError

_lock = threading.Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)


def client_ip(request: Request) -> str:
    if get_settings().trust_proxy:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def check_rate(request: Request, name: str, spec: str, *, user_id: int | None = None) -> None:
    """Lève 429 si plus de `limit` requêtes sont reçues dans `window` secondes pour cette clé."""
    if not get_settings().rate_limit_enabled:
        return
    limit_s, _, window_s = spec.partition("/")
    limit, window = int(limit_s), float(window_s or 60)
    key = f"{name}:{user_id if user_id is not None else client_ip(request)}"
    now = time.monotonic()
    with _lock:
        bucket = _hits[key]
        while bucket and now - bucket[0] > window:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(window - (now - bucket[0])))
            raise AppError(429, "RATE_LIMITED", headers={"Retry-After": str(retry_after)})
        bucket.append(now)
