"""Exceptions applicatives et gestionnaires d'erreurs (format uniforme, sans fuite d'information)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.i18n import parse_accept_language, translate
from app.core.logging import correlation_id_var

log = logging.getLogger("docuscan.errors")


class AppError(Exception):
    """Erreur métier : un code HTTP, un code stable et des paramètres de message."""

    def __init__(self, status_code: int, code: str, headers: dict[str, str] | None = None, **params: object):
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.params = params
        self.headers = headers or {}


def request_lang(request: Request) -> str:
    return parse_accept_language(request.headers.get("accept-language"), get_settings().default_language)


def error_body(code: str, lang: str, status_code: int, **params: object) -> dict:
    return {
        "error": {
            "code": code,
            "message": translate(code, lang, **params),
            "status": status_code,
            "correlation_id": correlation_id_var.get(),
            **({"details": params} if params else {}),
        }
    }


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            error_body(exc.code, request_lang(request), exc.status_code, **exc.params),
            status_code=exc.status_code,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        body = error_body("VALIDATION_ERROR", request_lang(request), 422)
        # On ne renvoie que l'emplacement et le type des erreurs, jamais les valeurs saisies.
        body["error"]["fields"] = [
            {"loc": [str(x) for x in e.get("loc", [])][1:], "type": e.get("type", "invalid")} for e in exc.errors()
        ]
        return JSONResponse(body, status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {401: "NOT_AUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 429: "RATE_LIMITED"}.get(
            exc.status_code, "INTERNAL_ERROR" if exc.status_code >= 500 else "VALIDATION_ERROR"
        )
        return JSONResponse(
            error_body(code, request_lang(request), exc.status_code),
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Le détail complet reste dans les journaux protégés ; le client ne reçoit qu'un identifiant.
        log.error("unhandled_exception", exc_info=exc, extra={"path": request.url.path})
        return JSONResponse(error_body("INTERNAL_ERROR", request_lang(request), 500), status_code=500)
