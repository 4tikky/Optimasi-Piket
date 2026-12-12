"""Check authorized synthetic Supabase logins against an approved API without logging credentials."""

import json
import os
from secrets import token_urlsafe
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

import jwt

from backend.app.auth import SupabaseJWT
from backend.app.errors import APIError
from scripts.inspect_hosted_supabase import ORIGIN


class VerificationError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, headers=None, payload=None):
    headers = dict(headers or {})
    if payload is not None:
        headers["Content-Type"] = "application/json"
    try:
        with build_opener(NoRedirect()).open(
            Request(url, json.dumps(payload).encode() if payload is not None else None, headers),
            timeout=12,
        ) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        return exc.code, {}


def required(name):
    value = os.getenv(name)
    if not value:
        raise VerificationError(f"Atur {name} melalui konfigurasi privat.")
    return value


def api_origin(value):
    parsed = urlsplit(value)
    local = parsed.scheme in {"http", "https"} and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    hosted = parsed.scheme == "https" and (parsed.hostname or "").endswith((".onrender.com", ".up.railway.app"))
    if (
        not (local or hosted)
        or parsed.username
        or parsed.password
        or parsed.path.strip("/")
        or parsed.query
        or parsed.fragment
    ):
        raise VerificationError("PIKETOPT_API_URL harus berupa origin loopback atau HTTPS Render atau Railway yang disetujui.")
    return value.rstrip("/")


def expect(label, response, status):
    code, body = response
    if code != status:
        raise VerificationError(f"{label}: HTTP {code}, diharapkan {status}.")
    return body


def verified_identity(verifier, token, api, role, student_id):
    if not isinstance(token, str):
        raise VerificationError(f"{role}: respons Auth tidak memuat access token.")
    subject = verifier.subject(token)
    header = {"Authorization": f"Bearer {token}"}
    identity = expect(f"{role} /me", request(f"{api}/api/v1/me", header), 200)
    if (
        UUID(identity["subject"]) != subject
        or identity["role"] != role
        or identity["student_id"] != student_id
    ):
        raise VerificationError(f"{role}: profil backend tidak cocok dengan peran atau identitas demo.")
    return subject, header


def verify():
    if required("SUPABASE_URL").rstrip("/") != ORIGIN:
        raise VerificationError("SUPABASE_URL harus menunjuk proyek Phase 6.1.1 yang dipilih.")
    api = api_origin(os.getenv("PIKETOPT_API_URL", "http://127.0.0.1:8000"))
    key = required("SUPABASE_PUBLISHABLE_KEY")
    if not key.startswith("sb_publishable_"):
        raise VerificationError("Gunakan publishable key Supabase untuk sesi demo.")
    auth_headers = {"apikey": key}
    admin = {
        "email": required("PIKETOPT_HOSTED_ADMIN_EMAIL"),
        "password": required("PIKETOPT_HOSTED_ADMIN_PASSWORD"),
    }
    student = {
        "email": required("PIKETOPT_HOSTED_STUDENT_EMAIL"),
        "password": required("PIKETOPT_HOSTED_STUDENT_PASSWORD"),
    }
    student_id = required("PIKETOPT_HOSTED_STUDENT_ID")
    verifier = SupabaseJWT(ORIGIN, os.getenv("SUPABASE_AUDIENCE", "authenticated"))

    expect("Health backend", request(f"{api}/health"), 200)
    spec = expect("OpenAPI", request(f"{api}/openapi.json"), 200)
    if not spec.get("openapi") or "/api/v1/me" not in spec.get("paths", {}):
        raise VerificationError("OpenAPI backend tidak memuat kontrak PiketOpt.")
    expect("Readiness backend", request(f"{api}/ready"), 200)
    expect("Tanpa token", request(f"{api}/api/v1/me"), 401)
    expect("Token tidak valid", request(f"{api}/api/v1/me", {"Authorization": "Bearer invalid"}), 401)
    password_endpoint = f"{ORIGIN}/auth/v1/token?grant_type=password"
    expect(
        "Kata sandi demo salah",
        request(password_endpoint, auth_headers, student | {"password": token_urlsafe(32)}),
        400,
    )
    semester = "2026-GENAP"
    other_student = None
    for role, credentials, linked_id, dashboard in (
        ("ADMIN", admin, None, "admin"),
        ("STUDENT", student, student_id, "student"),
    ):
        session = expect(f"Login {role}", request(password_endpoint, auth_headers, credentials), 200)
        subject, header = verified_identity(verifier, session.get("access_token"), api, role, linked_id)
        expect(f"Dashboard {role}", request(f"{api}/api/v1/dashboard/{dashboard}", header), 200)
        if role == "ADMIN":
            students = expect("Master data pengurus", request(f"{api}/api/v1/students?limit=2", header), 200)
            other_student = next((row["id"] for row in students["items"] if row["id"] != student_id), None)
            if other_student is None:
                raise VerificationError("Diperlukan satu ID sintetis pembanding dari master data.")
            expect("Input pekan 5", request(f"{api}/api/v1/semesters/{semester}/weeks/5", header), 200)
        else:
            for path in (
                f"/semesters/{semester}/commitments/me",
                "/students/me/history",
                "/students/me/workload",
            ):
                expect("Data pribadi santri", request(f"{api}/api/v1{path}", header), 200)
            expect("Akses pengurus oleh santri", request(f"{api}/api/v1/dashboard/admin", header), 403)
            expect("Detail santri lain", request(f"{api}/api/v1/students/{quote(other_student, safe='')}", header), 404)
            # An empty body cannot satisfy the required StudentInput even if authorization regresses.
            expect("Mutasi pengurus oleh santri", request(f"{api}/api/v1/students", header, {}), 403)
        refresh_token = session.get("refresh_token")
        if not isinstance(refresh_token, str):
            raise VerificationError(f"{role}: respons Auth tidak memuat refresh token.")
        refreshed = expect(
            f"Refresh {role}",
            request(
                f"{ORIGIN}/auth/v1/token?grant_type=refresh_token",
                auth_headers,
                {"refresh_token": refresh_token},
            ),
            200,
        )
        refreshed_subject, _ = verified_identity(
            verifier, refreshed.get("access_token"), api, role, linked_id
        )
        if refreshed_subject != subject:
            raise VerificationError(f"{role}: subjek berubah setelah refresh.")
        print(f"{role}: login, validasi JWT, profil, dashboard dan refresh lulus.")


if __name__ == "__main__":
    try:
        verify()
    except VerificationError as exc:
        raise SystemExit(str(exc)) from None
    except APIError:
        raise SystemExit("JWT hosted ditolak oleh verifier PiketOpt.") from None
    except (ValueError, OSError, KeyError, TypeError, jwt.PyJWTError):
        raise SystemExit(
            "Verifikasi Auth gagal. Periksa jaringan, respons Auth dan konfigurasi API."
        ) from None
