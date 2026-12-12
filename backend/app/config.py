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
        return cls(
            os.environ["DATABASE_URL"],
            os.environ["SUPABASE_URL"],
            os.getenv("SUPABASE_AUDIENCE", "authenticated"),
            os.getenv("APP_ENV", "production"),
            tuple(x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()),
            int(os.getenv("OPTIMIZATION_TIMEOUT_SECONDS", "90")),
        )
