"""Validate and materialize an operator-supplied PostgreSQL CA bundle at runtime."""

import os
import re
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from cryptography import x509

CERTIFICATE = re.compile(
    r"-----BEGIN CERTIFICATE-----\n[A-Za-z0-9+/=\n]+-----END CERTIFICATE-----"
)
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
_CA_LOCK = Lock()


class SupabaseCAError(ValueError):
    def __init__(self, category):
        self.category = category
        super().__init__(f"SUPABASE_DB_CA_CERT ditolak ({category}).")


@cache
def _write_ca_bundle(pem):
    if len(pem) > 128 * 1024:
        raise SupabaseCAError("tls_ca_parse_error")
    pem = pem.replace("\r\n", "\n").strip()
    if PRIVATE_KEY.search(pem):
        raise SupabaseCAError("tls_ca_private_key_rejected")
    blocks = CERTIFICATE.findall(pem)
    if not blocks or CERTIFICATE.sub("", pem).strip():
        raise SupabaseCAError("tls_ca_parse_error")

    now = datetime.now(timezone.utc)
    for block in blocks:
        try:
            certificate = x509.load_pem_x509_certificate(block.encode("ascii"))
            extensions = certificate.extensions
        except (ValueError, x509.DuplicateExtension):
            raise SupabaseCAError("tls_ca_parse_error") from None
        try:
            constraints = extensions.get_extension_for_class(x509.BasicConstraints).value
        except x509.ExtensionNotFound:
            raise SupabaseCAError("tls_ca_not_ca") from None
        if not constraints.ca:
            raise SupabaseCAError("tls_ca_not_ca")
        try:
            usage = extensions.get_extension_for_class(x509.KeyUsage).value
        except x509.ExtensionNotFound:
            pass
        else:
            if not usage.key_cert_sign:
                raise SupabaseCAError("tls_ca_not_ca")
        if certificate.not_valid_after_utc <= now:
            raise SupabaseCAError("tls_ca_expired")
        if certificate.not_valid_before_utc > now:
            raise SupabaseCAError("tls_ca_not_yet_valid")

    try:
        directory = TemporaryDirectory(prefix="piketopt-supabase-ca-", dir="/tmp")
        path = Path(directory.name) / "ca.crt"
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii") as file:
            file.write("\n".join(blocks) + "\n")
    except OSError:
        raise SupabaseCAError("tls_ca_runtime_file_error") from None
    # Keep the private directory alive for the process and reuse it for the same PEM.
    return directory


def ssl_root_cert(default):
    pem = os.getenv("SUPABASE_DB_CA_CERT")
    if pem is None:
        return default
    with _CA_LOCK:
        return str(Path(_write_ca_bundle(pem).name) / "ca.crt")
