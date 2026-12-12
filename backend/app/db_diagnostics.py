"""Classify PostgreSQL failures without emitting driver messages or connection parameters."""

import logging
import re

import psycopg

from .db import READINESS_QUERY

LOGGER = logging.getLogger("uvicorn.error")
SQLSTATE = re.compile(r"[0-9A-Z]{5}")


def failure_details(exc):
    state = getattr(exc, "sqlstate", None)
    state = state if isinstance(state, str) and SQLSTATE.fullmatch(state) else None
    # libpq connection failures often reach Psycopg without a SQLSTATE. Match known
    # messages internally and only return a fixed label, never the matched text.
    primary = getattr(getattr(exc, "diag", None), "message_primary", None)
    message = (primary or str(exc)).casefold()

    if state == "42501":
        category = "insufficient_privileges"
    elif state == "57014":
        category = "query_timeout" if "statement timeout" in message else "query_canceled"
    elif state == "55P03" and "lock timeout" in message:
        category = "query_timeout"
    elif state in {"3F000", "42P01"}:
        category = "schema_not_ready"
    elif any(text in message for text in (
        "tenant or user not found", "authentication error, reason:", "pooler authentication failed",
    )):
        category = "session_pooler_authentication_failure"
    elif state == "28P01" or "password authentication failed" in message:
        category = "invalid_database_credentials"
    elif state == "28000":
        category = "database_authentication_failure"
    elif any(text in message for text in (
        "could not translate host name", "temporary failure in name resolution",
        "name or service not known", "failed to resolve host",
    )):
        category = "dns_resolution_failure"
    elif any(text in message for text in (
        "certificate verify failed", "certificate verification failed", "does not match host name",
        "server certificate does not match", "root certificate file",
    )):
        category = "tls_certificate_verification_failure"
    elif "connection refused" in message:
        category = "tcp_connection_refused"
    elif any(text in message for text in ("connection timed out", "connect: operation timed out")):
        category = "tcp_timeout"
    elif type(exc).__name__ == "ConnectionTimeout" or "timeout expired" in message:
        category = "postgres_connection_timeout"
    else:
        category = "operational_error"
    return category, type(exc).__name__, state or "unavailable"


def log_failure(logger, exc, *, probe=False):
    logger.warning(
        ("postgres_probe" if probe else "postgres_request") + " category=%s exception=%s sqlstate=%s",
        *failure_details(exc),
    )


def run_probe(database):
    """Run the readiness query once in a read-only transaction and emit a fixed result."""
    try:
        with database.transaction(read_only=True) as conn:
            conn.execute(READINESS_QUERY)
    except psycopg.Error as exc:
        log_failure(LOGGER, exc, probe=True)
        return False
    LOGGER.info("postgres_probe category=ready")
    return True
