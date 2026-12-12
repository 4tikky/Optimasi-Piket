from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .errors import APIError

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    subject: UUID
    role: str
    student_id: str | None


class SupabaseJWT:
    def __init__(self, url, audience, key_resolver=None):
        self.issuer = f"{url.rstrip('/')}/auth/v1"
        self.audience = audience
        jwks = jwt.PyJWKClient(f"{self.issuer}/.well-known/jwks.json", timeout=4, lifespan=300)
        self.key_resolver = key_resolver or (lambda token: jwks.get_signing_key_from_jwt(token).key)

    def subject(self, token):
        try:
            if len(token) > 8192 or jwt.get_unverified_header(token).get("alg") not in {
                "RS256",
                "ES256",
            }:
                raise jwt.InvalidTokenError("unsupported algorithm")
            claims = jwt.decode(
                token,
                self.key_resolver(token),
                algorithms=["RS256", "ES256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["iss", "aud", "exp", "sub"]},
            )
            return UUID(claims["sub"])
        except (jwt.InvalidTokenError, jwt.PyJWKClientError, ValueError, TypeError, OSError) as exc:
            raise APIError(401, "INVALID_TOKEN", "Token autentikasi tidak sah.") from exc


def principal(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise APIError(401, "AUTH_REQUIRED", "Bearer token diperlukan.")
    subject = request.app.state.auth.subject(credentials.credentials)
    with request.app.state.db.transaction() as db:
        row = db.execute(
            "SELECT role,student_id FROM profiles WHERE subject=%s AND active", (subject,)
        ).fetchone()
    if row is None:
        raise APIError(403, "PROFILE_UNAVAILABLE", "Akun belum memiliki profil aktif.")
    return Principal(subject, row["role"], row["student_id"])


def admin(user: Principal = Depends(principal)):
    if user.role != "ADMIN":
        raise APIError(403, "ADMIN_REQUIRED", "Akses pengurus diperlukan.")
    return user


def student(user: Principal = Depends(principal)):
    if user.role != "STUDENT":
        raise APIError(403, "STUDENT_REQUIRED", "Akses santri diperlukan.")
    return user


def check_auth_url(value, environment):
    parsed = urlsplit(value)
    local_http = environment in {"local", "test"} and parsed.hostname in {
        "localhost",
        "127.0.0.1",
        "supabase-auth",
    }
    if (
        (parsed.scheme != "https" and not (parsed.scheme == "http" and local_http))
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path.strip("/")
    ):
        raise ValueError("SUPABASE_URL must identify a trusted Supabase origin")
