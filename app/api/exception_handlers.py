import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException

from app.core.exceptions import ConflictError, DomainError, NotFoundError
from app.schemas.error import ErrorContent, ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)
HTTP_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "TOO_MANY_REQUESTS",
    500: "INTERNAL_SERVER_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def build_error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorContent(code=code, message=message, details=details or [])
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers={
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "SAMEORIGIN",
            "Referrer-Policy": "no-referrer",
            **(headers or {}),
        },
    )


async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    if isinstance(exc, NotFoundError):
        return build_error_response(404, exc.code, "Resource not found")
    if isinstance(exc, ConflictError):
        return build_error_response(409, exc.code, "Resource conflict")
    return build_error_response(422, exc.code, "Validation failed")


async def request_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        ErrorDetail(
            field=".".join(map(str, error["loc"])),
            message="Invalid request value",
            type=error["type"],
        )
        for error in exc.errors()
    ]
    return build_error_response(
        422, "VALIDATION_ERROR", "Request validation failed", details
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    messages = {
        404: "Not Found",
        405: "Method Not Allowed",
        503: "Database unavailable",
    }
    return build_error_response(
        exc.status_code,
        HTTP_ERROR_CODES.get(exc.status_code, "HTTP_ERROR"),
        messages.get(exc.status_code, "Request failed"),
        headers=exc.headers,
    )


async def unavailable_handler(request: Request, exc: OperationalError) -> JSONResponse:
    logger.error("Database operation failed: %s", type(exc).__name__)
    return build_error_response(503, "SERVICE_UNAVAILABLE", "Database unavailable")


async def database_error_handler(
    request: Request, exc: SQLAlchemyError
) -> JSONResponse:
    logger.error("Database error: %s", type(exc).__name__)
    return build_error_response(500, "INTERNAL_SERVER_ERROR", "Internal server error")


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unexpected application error: %s", type(exc).__name__)
    return build_error_response(500, "INTERNAL_SERVER_ERROR", "Internal server error")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, domain_error_handler)
    app.add_exception_handler(RequestValidationError, request_validation_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(OperationalError, unavailable_handler)
    app.add_exception_handler(SQLAlchemyError, database_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
