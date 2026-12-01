"""Application FastAPI DocuScan."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.responses import Response

from app import __version__
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.deps import UNSAFE_METHODS, origin_allowed
from app.core.errors import error_body, install_error_handlers, request_lang
from app.core.logging import configure_logging, correlation_id_var
from app.db.session import session_scope
from app.documents.storage import LocalStorage

log = logging.getLogger("docuscan.api")


def bootstrap_admin() -> None:
    """Crée le compte administrateur initial si ADMIN_EMAIL / ADMIN_PASSWORD sont définis (idempotent)."""
    from app.core.security import hash_password
    from app.db.models import User

    cfg = get_settings()
    if not (cfg.admin_email and cfg.admin_password):
        return
    with session_scope() as db:
        if db.query(User.id).filter(User.role == "admin").first() is None:
            db.add(User(email=cfg.admin_email.strip().lower(), password_hash=hash_password(cfg.admin_password),
                        role="admin"))
            log.info("admin_bootstrapped")


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    configure_logging(cfg.log_level)
    cfg.validate_for_runtime()
    LocalStorage()  # crée les répertoires de stockage
    try:
        bootstrap_admin()
        from app.workers.recovery import recover_stale_jobs

        with session_scope() as db:
            recover_stale_jobs(db)
    except Exception as exc:  # la base peut ne pas être prête : /health le signalera
        log.error("startup_tasks_failed", extra={"exc_type": type(exc).__name__})
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    app = FastAPI(title="DocuScan API", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)

    @app.middleware("http")
    async def observability_and_security(request: Request, call_next) -> Response:
        incoming = request.headers.get("x-request-id", "")
        cid = incoming if incoming.isalnum() and len(incoming) <= 64 else uuid.uuid4().hex
        token = correlation_id_var.set(cid)
        started = time.perf_counter()
        try:
            if request.method in UNSAFE_METHODS and not origin_allowed(request):
                response: Response = JSONResponse(
                    error_body("ORIGIN_NOT_ALLOWED", request_lang(request), 403), status_code=403)
            else:
                response = await call_next(request)
        except Exception as exc:
            log.error("request_crashed", exc_info=exc)
            response = JSONResponse(error_body("INTERNAL_ERROR", request_lang(request), 500), status_code=500)
        response.headers["X-Request-ID"] = cid
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        route = request.scope.get("route")
        log.info("request", extra={
            "method": request.method, "path": getattr(route, "path", request.url.path),  # jamais la query string
            "status": response.status_code, "duration_ms": int((time.perf_counter() - started) * 1000),
            "user_id": getattr(request.state, "user_id", None),
        })
        correlation_id_var.reset(token)
        return response

    install_error_handlers(app)
    app.include_router(api_router)

    dist = Path(cfg.frontend_dist) if cfg.frontend_dist else None
    if dist and (dist / "index.html").is_file():
        from fastapi.staticfiles import StaticFiles

        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str):
            if full_path.startswith("api/"):
                return JSONResponse(error_body("NOT_FOUND", cfg.default_language, 404), status_code=404)
            candidate = (dist / full_path).resolve()
            if full_path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-store"})

    return app


app = create_app()
