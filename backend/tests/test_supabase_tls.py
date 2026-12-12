import logging
import os
import shlex
import socket
import stat
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict

from backend.app.db_diagnostics import failure_details
from backend.app.main import create_app
from backend.app.supabase_tls import SupabaseCAError, ssl_root_cert
from scripts.inspect_hosted_supabase import ORIGIN, PROJECT, hosted_dsn

POOLER = f"postgresql://postgres.{PROJECT}@aws-0-fixture.pooler.supabase.com:5432/postgres?sslmode=verify-full"


def issued_certificate(name, key, *, ca, issuer=None, signing_key=None, expired=False):
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer.subject if issuer else subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=2))
        .not_valid_after(now + timedelta(days=-1 if expired else 2))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
    )
    if not ca:
        certificate = certificate.add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
    return certificate.sign(signing_key or key, hashes.SHA256())


@pytest.fixture(scope="module")
def certificate_authority():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return issued_certificate("PiketOpt disposable TLS test CA", key, ca=True), key


def pem(certificate):
    return certificate.public_bytes(serialization.Encoding.PEM).decode("ascii")


def test_custom_ca_is_private_and_reuses_same_effective_pooler_dsn(monkeypatch, certificate_authority):
    certificate, _ = certificate_authority
    # Railway's multiline input may arrive with Windows line endings.
    monkeypatch.setenv("SUPABASE_DB_CA_CERT", pem(certificate).replace("\n", "\r\n"))
    with ThreadPoolExecutor(max_workers=2) as threads:
        first, second = threads.map(
            lambda dsn: conninfo_to_dict(hosted_dsn(dsn, PROJECT)),
            [POOLER + "&sslrootcert=system", POOLER],
        )
    path = Path(first["sslrootcert"])
    assert path == Path(second["sslrootcert"])
    assert path.is_file() and path.read_text() == pem(certificate)
    assert path.stat().st_uid == os.geteuid()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert first["sslmode"] == "verify-full"
    assert first["host"] == "aws-0-fixture.pooler.supabase.com" and first["port"] == "5432"


def test_unset_ca_preserves_system_and_explicit_ca_path(monkeypatch):
    monkeypatch.delenv("SUPABASE_DB_CA_CERT", raising=False)
    assert conninfo_to_dict(hosted_dsn(POOLER, PROJECT))["sslrootcert"] == "system"
    assert conninfo_to_dict(hosted_dsn(POOLER + "&sslrootcert=/trusted/ca.crt", PROJECT))["sslrootcert"] == "/trusted/ca.crt"


@pytest.mark.parametrize(("kind", "expected"), [
    ("empty", "tls_ca_parse_error"),
    ("invalid", "tls_ca_parse_error"),
    ("mixed", "tls_ca_private_key_rejected"),
    ("leaf", "tls_ca_not_ca"),
    ("expired", "tls_ca_expired"),
])
def test_invalid_explicit_ca_never_falls_back(monkeypatch, certificate_authority, kind, expected):
    ca, key = certificate_authority
    supplied = {
        "empty": "",
        "invalid": "-----BEGIN CERTIFICATE-----\nfixture-invalid-material\n-----END CERTIFICATE-----",
        "mixed": pem(ca) + "-----BEGIN PRIVATE KEY-----\nfixture-private-material\n-----END PRIVATE KEY-----",
        "leaf": pem(issued_certificate("piketopt.fixture", key, ca=False)),
        "expired": pem(issued_certificate("expired test CA", key, ca=True, expired=True)),
    }[kind]
    monkeypatch.setenv("SUPABASE_DB_CA_CERT", supplied)
    with pytest.raises(SupabaseCAError) as error:
        hosted_dsn(POOLER, PROJECT)
    assert error.value.category == expected
    assert "fixture-private-material" not in str(error.value)
    assert "fixture-invalid-material" not in str(error.value)


def test_startup_and_ready_share_runtime_ca(monkeypatch, certificate_authority, caplog):
    certificate, _ = certificate_authority
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "fixture")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PIKETOPT_DB_STARTUP_PROBE", "1")
    monkeypatch.setenv("SUPABASE_URL", ORIGIN)
    monkeypatch.setenv("DATABASE_URL", POOLER)
    monkeypatch.setenv("SUPABASE_DB_CA_CERT", pem(certificate))
    options = []
    commands = []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql):
            commands.append(sql)

    def connect(dsn, **kwargs):
        options.append(conninfo_to_dict(dsn))
        return Connection()

    monkeypatch.setattr("backend.app.db.psycopg.connect", connect)
    with caplog.at_level(logging.INFO), TestClient(create_app()) as client:
        assert client.get("/ready").status_code == 200
    assert len(options) == 2 and options[0] == options[1]
    assert options[0]["sslmode"] == "verify-full"
    assert Path(options[0]["sslrootcert"]).read_text() == pem(certificate)
    assert commands.count("SET TRANSACTION READ ONLY") == 2
    assert "postgres_probe category=ready" in caplog.text
    assert "BEGIN CERTIFICATE" not in caplog.text and POOLER not in caplog.text


def test_verify_full_with_disposable_tls_postgres(monkeypatch, tmp_path, certificate_authority):
    binaries = os.getenv("PIKETOPT_SSL_POSTGRES_BIN")
    if not binaries:
        pytest.skip("Set PIKETOPT_SSL_POSTGRES_BIN to TLS-enabled PostgreSQL binaries.")
    binaries = Path(binaries)
    ca, key = certificate_authority
    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    cert_file = tmp_path / "server.crt"
    key_file = tmp_path / "server.key"
    cert_file.write_text(pem(issued_certificate("localhost", leaf_key, ca=False, issuer=ca, signing_key=key)))
    key_file.write_bytes(leaf_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ))
    key_file.chmod(0o600)
    data = tmp_path / "data"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    def postgres(command, *args):
        subprocess.run([str(binaries / command), *args], check=True, capture_output=True, timeout=30)

    postgres("initdb", "-D", str(data), "-U", "postgres", "-A", "trust", "--no-locale", "--no-sync")
    options = shlex.join(["-h", "127.0.0.1", "-k", str(tmp_path), "-p", str(port), "-c", "ssl=on",
                          "-c", f"ssl_cert_file={cert_file}", "-c", f"ssl_key_file={key_file}"])
    postgres("pg_ctl", "start", "-D", str(data), "-l", str(tmp_path / "postgres.log"), "-w", "-o", options)
    try:
        monkeypatch.setenv("SUPABASE_DB_CA_CERT", pem(ca))
        ca_path = ssl_root_cert("system")
        settings = dict(host="localhost", hostaddr="127.0.0.1", port=port, user="postgres", dbname="postgres",
                        sslmode="verify-full", sslrootcert=ca_path, gssencmode="disable", connect_timeout=5)
        with psycopg.connect(**settings) as connection:
            assert connection.execute(
                "SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()"
            ).fetchone() == (True,)
        with pytest.raises(psycopg.OperationalError) as wrong_host:
            psycopg.connect(**(settings | {"host": "wrong-host.example.invalid"}))
        assert failure_details(wrong_host.value)[0] == "tls_hostname_verification_failure"

        other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        monkeypatch.setenv("SUPABASE_DB_CA_CERT", pem(issued_certificate("Unrelated test CA", other_key, ca=True)))
        with pytest.raises(psycopg.OperationalError) as wrong_ca:
            psycopg.connect(**(settings | {"sslrootcert": ssl_root_cert("system")}))
        assert failure_details(wrong_ca.value)[0] in {"tls_trust_chain_failure", "tls_certificate_verification_failure"}
    finally:
        postgres("pg_ctl", "stop", "-D", str(data), "-m", "fast", "-w")



def test_invalid_ca_is_reported_safely_at_startup_and_in_cli(monkeypatch, caplog):
    from scripts.inspect_hosted_supabase import main

    marker = "fixture-sensitive-non-pem"
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "fixture")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", ORIGIN)
    monkeypatch.setenv("DATABASE_URL", POOLER)
    monkeypatch.setenv("SUPABASE_DB_CA_CERT", marker)
    monkeypatch.setattr("sys.argv", ["inspect_hosted_supabase", "--probe"])
    with pytest.raises(SupabaseCAError) as app_error:
        create_app()
    with pytest.raises(SystemExit) as probe_error:
        main()
    assert probe_error.value.code == 1
    assert "postgres_startup category=tls_ca_parse_error" in caplog.text
    assert "postgres_probe category=tls_ca_parse_error" in caplog.text
    assert marker not in caplog.text + str(app_error.value)
