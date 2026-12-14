import logging
from contextlib import asynccontextmanager
from datetime import datetime

import psycopg
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from piketopt.rescheduling.models import WIB, DomainError

from . import analytics, master, operational, weekly
from .auth import SupabaseJWT
from .config import Settings
from .db import READINESS_QUERY, Database
from .db_diagnostics import log_failure, run_probe
from .errors import APIError
from .schemas import ErrorResponse
from .supabase_tls import SupabaseCAError

LOGGER = logging.getLogger(__name__)


def error(status, code, message, details=None):
    return JSONResponse(
        {"error": {"code": code, "message": message, "details": details}},
        status_code=status,
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


def create_app(settings=None, *, test_clock=None, test_key_resolver=None):
    try:
        settings = settings or Settings.from_env()
    except SupabaseCAError as exc:
        log_failure(LOGGER, exc, source="postgres_startup")
        raise
    if (test_clock or test_key_resolver) and settings.environment != "test":
        raise ValueError("Overrides are restricted to test settings")

    @asynccontextmanager
    async def lifespan(app):
        if settings.database_startup_probe:
            await run_in_threadpool(run_probe, app.state.db)
        yield

    app = FastAPI(
        title="PiketOpt API", version="1.0.0", description="API operasional Phase 6.1", lifespan=lifespan
    )
    app.state.settings = settings
    app.state.db = Database(settings.dsn)
    app.state.auth = SupabaseJWT(settings.supabase_url, settings.audience, test_key_resolver)
    app.state.clock = test_clock or (lambda: datetime.now(WIB))
    if settings.cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors),
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        )

    @app.exception_handler(APIError)
    async def api_error(request: Request, exc: APIError):
        return error(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        fields = [{"field": ".".join(map(str, row["loc"])), "type": row["type"]} for row in exc.errors()]
        return error(422, "INVALID_INPUT", "Format permintaan tidak sah.", fields)

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        statuses = {
            "TIDAK_BERWENANG": 403,
            "KEPEMILIKAN": 404,
            "PREVIEW_TIDAK_ADA": 404,
            "IZIN_TIDAK_ADA": 404,
            "ASSIGNMENT_TIDAK_ADA": 404,
            "INPUT": 422,
            "METODE": 422,
            "KONTEKS": 422,
            "KATALOG": 422,
            "JENIS_JADWAL": 422,
            "KEPUTUSAN": 422,
        }
        return error(statuses.get(exc.code, 409), exc.code, exc.detail)

    @app.exception_handler(psycopg.Error)
    async def database_error(request: Request, exc: psycopg.Error):
        is_readiness = request.scope.get("endpoint") is ready
        if not is_readiness and exc.sqlstate and exc.sqlstate.startswith("23"):
            status = 422 if exc.sqlstate in {"23502", "23503"} else 409
            return error(
                status, "DATA_CONFLICT", "Rujukan, kapasitas, atau keunikan data tidak terpenuhi."
            )
        log_failure(LOGGER, exc)
        if is_readiness or isinstance(exc, (psycopg.OperationalError, psycopg.errors.QueryCanceled)):
            return error(503, "DATABASE_UNAVAILABLE", "Database belum dapat menyelesaikan permintaan.")
        return error(500, "DATABASE_ERROR", "Terjadi kesalahan saat mengakses database.")

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception):
        LOGGER.error("Unexpected API exception: %s", type(exc).__name__)
        return error(500, "INTERNAL_ERROR", "Terjadi kesalahan internal.")

    @app.get("/health", tags=["Metadata"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["Metadata"])
    def ready():
        with app.state.db.transaction(read_only=True) as db:
            db.execute(READINESS_QUERY)
        return {"status": "ready"}

    for router in (analytics.router, master.router, weekly.router, operational.router):
        app.include_router(
            router,
            prefix="/api/v1",
            responses={
                401: {"model": ErrorResponse, "description": "Autentikasi diperlukan"},
                403: {"model": ErrorResponse, "description": "Akses ditolak"},
                404: {"model": ErrorResponse, "description": "Data tidak ditemukan"},
                409: {"model": ErrorResponse, "description": "Konflik data atau status"},
                422: {"model": ErrorResponse, "description": "Input tidak sah"},
            },
        )
    return app
