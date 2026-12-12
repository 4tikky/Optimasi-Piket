import os
from dataclasses import dataclass

from .auth import check_auth_url


@dataclass(frozen=True)
class Settings:
    dsn: str
    supabase_url: str
    audience: str = "authenticated"
    environment: str = "production"
    cors: tuple[str, ...] = ()
    timeout_seconds: int = 90
    database_startup_probe: bool = False

    def __post_init__(self):
        if self.environment not in {"local", "test", "production"}:
            raise ValueError("Unknown APP_ENV")
        if not self.dsn or not self.audience or not 10 <= self.timeout_seconds <= 120:
            raise ValueError("Invalid database/authentication/optimization settings")
        check_auth_url(self.supabase_url, self.environment)
        if any(
            not x.startswith(("http://", "https://")) or "*" in x or x.endswith("/") for x in self.cors
        ):
            raise ValueError("CORS_ORIGINS must contain exact origins")

    @classmethod
    def from_env(cls):
        dsn = os.environ["DATABASE_URL"]
        supabase_url = os.environ["SUPABASE_URL"]
        environment = os.getenv("APP_ENV", "production")
        render = os.getenv("RENDER") == "true"
        railway = bool(os.getenv("RAILWAY_ENVIRONMENT_ID"))
        if render or railway:
            from scripts.inspect_hosted_supabase import ORIGIN, POOLER_HOST, PROJECT, connection_options, hosted_dsn

            if environment != "production" or supabase_url.rstrip("/") != ORIGIN:
                raise ValueError("Hosted deployment requires production settings for the approved Supabase project")
            dsn = hosted_dsn(dsn, PROJECT)
            if not POOLER_HOST.fullmatch(connection_options(dsn)["host"]):
                raise ValueError("Hosted deployment requires the approved Supabase Session Pooler")
        return cls(
            dsn,
            supabase_url,
            os.getenv("SUPABASE_AUDIENCE", "authenticated"),
            environment,
            tuple(x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()),
            int(os.getenv("OPTIMIZATION_TIMEOUT_SECONDS", "90")),
            database_startup_probe=os.getenv("PIKETOPT_DB_STARTUP_PROBE") == "1",
        )
