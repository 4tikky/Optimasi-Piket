"""Link existing Supabase subjects or provision selected synthetic accounts on local Supabase."""

import argparse
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID

from backend.app.db import Database


def parse_assignment(value):
    name, _, identifier = value.partition("=")
    if not name or not identifier or name != "admin" and not name.startswith("S"):
        raise argparse.ArgumentTypeError("Gunakan admin=<uuid> atau S001=<uuid>.")
    try:
        return name, UUID(identifier)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Subjek harus UUID dari Supabase Auth.") from exc


def link(db, name, subject):
    student_id = None if name == "admin" else name
    if (
        student_id
        and not db.execute("SELECT 1 FROM students WHERE id=%s AND synthetic", (student_id,)).fetchone()
    ):
        raise ValueError("Gunakan santri sintetis yang telah diimpor.")
    current = db.execute(
        "SELECT subject,role,student_id,synthetic FROM profiles WHERE subject=%s OR student_id=%s",
        (subject, student_id),
    ).fetchall()
    role = "STUDENT" if student_id else "ADMIN"
    if current:
        if current == [{"subject": subject, "role": role, "student_id": student_id, "synthetic": True}]:
            return
        raise ValueError("Subjek atau ID santri sudah terhubung ke profil berbeda.")
    db.execute(
        "INSERT INTO profiles(subject,role,student_id,synthetic) VALUES (%s,%s,%s,true)",
        (subject, role, student_id),
    )


def create_local(names):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    if os.getenv("APP_ENV") != "local" or urlsplit(base).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Pembuatan akun otomatis hanya didukung untuk Supabase lokal.")
    secret = os.environ["SUPABASE_LOCAL_ADMIN_KEY"]
    password = os.environ["PIKETOPT_DEMO_PASSWORD"]
    if len(password) < 12:
        raise ValueError("Kata sandi demo lokal minimal 12 karakter.")
    for name in names:
        email = f"piketopt-{name.lower()}@demo.invalid"
        headers = {
            "apikey": secret,
            "Authorization": f"Bearer {secret}",
            "Content-Type": "application/json",
        }
        payload = json.dumps({"email": email, "password": password, "email_confirm": True}).encode()
        request = Request(f"{base}/auth/v1/admin/users", data=payload, headers=headers, method="POST")
        try:
            with urlopen(request, timeout=10) as response:
                user = json.load(response)
        except HTTPError as exc:
            if exc.code not in {409, 422}:
                raise ValueError(f"Supabase lokal mengembalikan HTTP {exc.code}.") from None
            for page in range(1, 21):
                users = Request(f"{base}/auth/v1/admin/users?page={page}&per_page=100", headers=headers)
                with urlopen(users, timeout=10) as response:
                    items = json.load(response)["users"]
                user = next((item for item in items if item.get("email") == email), None)
                if user or len(items) < 100:
                    break
            if not user:
                raise ValueError(f"Akun {email} belum dapat dicocokkan.") from None
        yield name, UUID(user["id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--link-existing", action="append", type=parse_assignment)
    group.add_argument("--create-local", nargs="+", metavar="ACCOUNT")
    options = parser.parse_args()
    store = Database(os.environ["DATABASE_URL"])
    if options.create_local:
        with store.transaction() as db:
            for name in options.create_local:
                if (
                    name != "admin"
                    and not db.execute(
                        "SELECT 1 FROM students WHERE id=%s AND synthetic", (name,)
                    ).fetchone()
                ):
                    parser.error("Akun lokal harus admin atau ID santri sintetis hasil impor.")
    records = options.link_existing or list(create_local(options.create_local))
    with store.transaction() as db:
        for name, subject in records:
            link(db, name, subject)
    print(f"{len(records)} profil sintetis terhubung.")


if __name__ == "__main__":
    main()
