import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from uuid import uuid4

import httpx
import yaml
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.exceptions import HTTPException

from app import errors
from app.calendar import Calendar
from app.config import Settings
from app.routers import bookings, public, reports, resources
from app.services.bookings import expiration_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    app.state.settings = settings
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with httpx.AsyncClient(
            base_url=settings.calendar_base_url,
            timeout=httpx.Timeout(2, connect=1),
            trust_env=False,
        ) as client:
            app.state.calendar = Calendar(client, settings.calendar_ttl)
            worker = asyncio.create_task(expiration_loop(app.state.sessions))
            try:
                yield
            finally:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker
    finally:
        await engine.dispose()


app = FastAPI(lifespan=lifespan)
for module in (public, resources, bookings, reports):
    app.include_router(module.router, prefix="/api/v1")

# Swagger UI использует тот же контракт, что и клиенты сервиса
contract = yaml.safe_load(
    (Path(__file__).resolve().parents[1] / "openapi.yaml").read_text(encoding="utf-8")
)


def openapi():
    return contract


app.openapi = openapi


def error_response(status, code, message, details=None):
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
                "request_id": uuid4().hex,
            }
        },
    )


@app.exception_handler(errors.DomainError)
async def domain_error(request, exc):
    codes = {
        errors.Unauthorized: 401,
        errors.Forbidden: 403,
        errors.NotFound: 404,
        errors.Conflict: 409,
        errors.InvalidData: 422,
    }
    return error_response(codes.get(type(exc), 400), exc.code, str(exc), exc.details)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    issues = {
        "missing": "required",
        "greater_than_equal": "minimum",
        "less_than_equal": "maximum",
        "string_too_short": "minimum",
        "string_too_long": "maximum",
        "literal_error": "enum",
    }
    details = []
    for error in exc.errors():
        parts = error["loc"][1:]
        field = "".join(
            f"[{part}]" if isinstance(part, int) else f".{part}" for part in parts
        ).lstrip(".")
        details.append(
            {"field": field, "issue": issues.get(error["type"], "format"), "message": error["msg"]}
        )
    return error_response(422, "VALIDATION_ERROR", "Некорректные данные запроса", details)


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error_response(exc.status_code, "INVALID_REQUEST", "Недопустимый запрос")


@app.exception_handler(Exception)
async def internal_error(request, exc):
    return error_response(500, "INTERNAL_ERROR", "Внутренняя ошибка сервиса")
