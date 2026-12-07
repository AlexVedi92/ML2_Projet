"""Exceptions applicatives et gestionnaires d'erreurs JSON standardisés."""

from __future__ import annotations

import logging
import math
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .schemas import ErrorDetail, ErrorResponse, utc_now

logger = logging.getLogger("eve.api.errors")


def _safe_json_value(value: Any) -> Any:
    """Rend une valeur sûre pour JSON (notamment NaN/Infinity rejetés par Pydantic)."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


class APIError(Exception):
    """Exception métier retournant une enveloppe ErrorResponse cohérente."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: list[ErrorDetail] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.details = details or []


def register_exception_handlers(app: FastAPI) -> None:
    """Enregistre les gestionnaires d'erreurs sur l'application FastAPI."""

    @app.exception_handler(APIError)
    async def handle_api_error(_request: Request, exc: APIError) -> JSONResponse:
        payload = ErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            details=exc.details,
            timestamp=utc_now(),
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details: list[ErrorDetail] = []
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", ()) if part != "body"]
            field_name = ".".join(loc) if loc else None
            details.append(
                ErrorDetail(
                    field=field_name,
                    reason=err.get("msg", "Valeur invalide"),
                    received=_safe_json_value(err.get("input")),
                )
            )
        payload = ErrorResponse(
            error_code="VALIDATION_ERROR",
            message="Les données d'entrée ne respectent pas le contrat attendu.",
            details=details,
            timestamp=utc_now(),
        )
        return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            503: "DEPENDENCY_UNAVAILABLE",
        }
        payload = ErrorResponse(
            error_code=code_map.get(exc.status_code, f"HTTP_{exc.status_code}"),
            message=str(exc.detail),
            details=[],
            timestamp=utc_now(),
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erreur interne inattendue : %s", exc)
        payload = ErrorResponse(
            error_code="INTERNAL_ERROR",
            message="Une erreur interne inattendue est survenue.",
            details=[],
            timestamp=utc_now(),
        )
        return JSONResponse(status_code=500, content=payload.model_dump(mode="json"))
