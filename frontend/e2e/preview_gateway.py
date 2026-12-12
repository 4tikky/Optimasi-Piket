"""Local preview gateway. Place behind the authenticated Codex preview portal."""

import http.client
import os
from contextlib import closing
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE = "/phase-6.2/"
PROXY_PREFIXES = (BASE, "/api/v1/", "/auth/v1/")


class Gateway(SimpleHTTPRequestHandler):
    vite_port = 5174

    def do_GET(self):
        self.dispatch()

    def do_HEAD(self):
        self.dispatch()

    def do_OPTIONS(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch()

    def do_PATCH(self):
        self.dispatch()

    def do_PUT(self):
        self.dispatch()

    def dispatch(self):
        path = unquote(urlsplit(self.path).path)
        if path == BASE[:-1]:
            self.send_response(302)
            self.send_header("Location", BASE)
            self.end_headers()
        elif path.startswith(PROXY_PREFIXES):
            internal_asset = path.startswith(f"{BASE}node_modules/.vite/")
            if path.startswith(BASE) and (
                "/@fs/" in path
                or ".." in path.split("/")
                or any(
                    part.startswith(".") and not (part == ".vite" and internal_asset)
                    for part in path.split("/")
                    if part
                )
            ):
                self.send_error(404)
                return
            self.forward()
        elif self.command == "GET":
            super().do_GET()
        elif self.command == "HEAD":
            super().do_HEAD()
        else:
            self.send_error(404)

    def forward(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 2_000_000:
            self.send_error(413)
            return
        request_headers = {
            key: self.headers[key]
            for key in (
                "Accept",
                "Origin",
                "Authorization",
                "Content-Type",
                "Idempotency-Key",
                "apikey",
                "x-client-info",
                "x-supabase-api-version",
            )
            if key in self.headers
        }
        with closing(
            http.client.HTTPConnection("127.0.0.1", self.vite_port, timeout=150)
        ) as upstream:
            try:
                upstream.request(
                    self.command,
                    self.path,
                    self.rfile.read(length) if length else None,
                    request_headers,
                )
                response = upstream.getresponse()
                self.send_response(response.status)
                for key, value in response.getheaders():
                    if key.lower() not in {
                        "connection",
                        "transfer-encoding",
                        "server",
                        "date",
                    }:
                        self.send_header(key, value)
                self.end_headers()
                if self.command != "HEAD":
                    while chunk := response.read(65536):
                        self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                return
            except OSError:
                self.send_error(503, "Local preview upstream unavailable")

    def log_message(self, _format, *args):
        # Avoid emitting headers, query parameters, or credentials.
        return


if __name__ == "__main__":
    root = Path(os.environ["PIKETOPT_PREVIEW_ARTIFACT_DIRECTORY"]).resolve(strict=True)
    Gateway.vite_port = int(os.getenv("PIKETOPT_VITE_PORT", "5174"))
    server = ThreadingHTTPServer(
        ("0.0.0.0", 3000), partial(Gateway, directory=str(root))
    )
    server.serve_forever()
