"""Loopback-only signed-token harness for synthetic browser tests."""

import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

import jwt
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Header, Request
from fastapi.responses import JSONResponse, Response
from pgserver import get_server

from backend.app.config import Settings
from backend.app.db import Database, migrate
from backend.app.main import create_app
from piketopt.rescheduling.models import WIB
from scripts.import_demo_data import seed


def main():
    if os.environ.get("DATABASE_URL"):
        raise SystemExit(
            "Unset DATABASE_URL before starting the isolated browser fixture."
        )
    admin_password = os.environ["PIKETOPT_DEMO_ADMIN"]
    student_password = os.environ["PIKETOPT_DEMO_STUDENT"]
    derivation = os.environ.get("PIKETOPT_E2E_DERIVATION")
    control = os.environ.get("PIKETOPT_E2E_CONTROL")
    port = int(os.environ.get("PIKETOPT_DEMO_PORT", "8764"))
    origin = f"http://127.0.0.1:{port}"
    if (
        min(len(admin_password), len(student_password)) < 16
        or admin_password == student_password
    ):
        raise SystemExit("Use different generated passwords of at least 16 characters.")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    clock = datetime(2026, 1, 31, 9, tzinfo=WIB)
    people = {}
    sessions = {}

    with TemporaryDirectory(prefix="piketopt-browser-") as directory:
        with get_server(Path(directory) / "db", cleanup_mode="delete") as postgres:
            dsn = postgres.get_uri()
            migrate(dsn)
            with Database(dsn).transaction() as db:
                seed(db)
                subjects = [("pengurus", "ADMIN", None)]
                students = [
                    row["id"]
                    for row in db.execute(
                        "SELECT id FROM students WHERE synthetic ORDER BY id"
                    )
                ]
                subjects.extend(
                    (student.lower(), "STUDENT", student)
                    for student in students
                    if derivation or student == "S001"
                )
                for name, role, student in subjects:
                    email = f"{name}@piketopt.test"
                    sub = uuid5(NAMESPACE_URL, f"piketopt.browser/{email}")
                    db.execute(
                        "INSERT INTO profiles(subject,role,student_id,synthetic) VALUES (%s,%s,%s,true)",
                        (sub, role, student),
                    )
                    if role == "ADMIN":
                        password = admin_password
                    elif student == "S001":
                        password = student_password
                    else:
                        password = hmac.new(
                            derivation.encode(), email.encode(), hashlib.sha256
                        ).hexdigest()
                    people[email] = str(sub), password
            app = create_app(
                Settings(dsn, origin, environment="test"),
                test_clock=lambda: clock,
                test_key_resolver=lambda _: key.public_key(),
            )

            @app.post("/auth/v1/token", include_in_schema=False)
            async def token(request: Request, grant_type: str):
                body = await request.json()
                if grant_type == "refresh_token":
                    email = sessions.pop(str(body.get("refresh_token", "")), None)
                elif grant_type == "password":
                    email = str(body.get("email", "")).lower()
                    if email not in people or not hmac.compare_digest(
                        people[email][1], str(body.get("password", ""))
                    ):
                        email = None
                else:
                    email = None
                if not email:
                    return JSONResponse(
                        status_code=400,
                        content={
                            "code": "invalid_credentials",
                            "msg": "Invalid credentials",
                        },
                    )
                sub = people[email][0]
                now = datetime.now(timezone.utc)
                token = jwt.encode(
                    {
                        "sub": sub,
                        "aud": "authenticated",
                        "iss": f"{origin}/auth/v1",
                        "exp": now + timedelta(hours=1),
                        "iat": now,
                        "role": "authenticated",
                        "email": email,
                    },
                    key,
                    algorithm="RS256",
                )
                refresh = token_urlsafe(32)
                sessions[refresh] = email
                return {
                    "access_token": token,
                    "refresh_token": refresh,
                    "expires_in": 3600,
                    "token_type": "bearer",
                    "user": {
                        "id": sub,
                        "email": email,
                        "aud": "authenticated",
                        "role": "authenticated",
                        "app_metadata": {},
                        "user_metadata": {},
                    },
                }

            @app.post("/auth/v1/logout", include_in_schema=False)
            def logout(authorization: str = Header(default="")):
                try:
                    sub = str(
                        app.state.auth.subject(authorization.removeprefix("Bearer "))
                    )
                except Exception:
                    return JSONResponse(
                        status_code=401, content={"msg": "Invalid credentials"}
                    )
                for refresh, email in tuple(sessions.items()):
                    if people[email][0] == sub:
                        sessions.pop(refresh)
                return Response(status_code=204)

            if control:

                @app.post("/__fixture/clock", include_in_schema=False)
                async def time_travel(
                    request: Request, x_fixture_key: str = Header(default="")
                ):
                    nonlocal clock
                    if not hmac.compare_digest(control, x_fixture_key):
                        return JSONResponse(status_code=403, content={})
                    target = datetime.fromisoformat((await request.json())["at"])
                    if target.tzinfo is None:
                        return JSONResponse(status_code=422, content={})
                    clock = target.astimezone(WIB)
                    return {"ok": True}

            uvicorn.run(app, host="127.0.0.1", port=port, access_log=False)


if __name__ == "__main__":
    main()
