"""Run a loopback-only disposable PiketOpt demo or repeat its browser evidence."""
import argparse
import json
import os
import secrets
import signal
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from time import monotonic, sleep
from urllib.request import urlopen

from scripts.dataset import ROOT

PORT = 55173
BACKEND = "http://127.0.0.1:8764"
FRONTEND = f"http://127.0.0.1:{PORT}"
SPECS = ("commitments.spec.ts", "weekly.spec.ts", "workflow.spec.ts")
ACCOUNTS = ("PIKETOPT_DEMO_ADMIN", "PIKETOPT_DEMO_STUDENT")
CONTROL = "PIKETOPT_E2E_CONTROL"


def settings(manual):
    values = {key: os.environ.get(key, "") for key in (*ACCOUNTS, CONTROL)} if manual else {
        key: secrets.token_urlsafe(24) for key in (*ACCOUNTS, CONTROL)
    }
    if any(len(value) < 16 for value in values.values()) or len(set(values.values())) != len(values):
        raise SystemExit("Siapkan tiga nilai lokal berbeda dengan panjang minimal 16 karakter.")
    env = {key: value for key, value in os.environ.items()
           if key != "DATABASE_URL" and key != "SUPABASE_URL"
           and not key.startswith(("VITE_", "PIKETOPT_"))}
    env.update(values, PIKETOPT_E2E_DERIVATION=secrets.token_urlsafe(24),
               PIKETOPT_VITE_PORT=str(PORT), PIKETOPT_API_PROXY=BACKEND, PIKETOPT_E2E_PROXY="1",
               VITE_SUPABASE_URL="same-origin", VITE_SUPABASE_PUBLISHABLE_KEY="local-preview-client",
               VITE_API_BASE_URL="")
    return env


def stop(process):
    if process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def wait_ready(services):
    deadline = monotonic() + 60
    while monotonic() < deadline:
        if any(service.poll() is not None for service in services):
            raise SystemExit("Fixture lokal berhenti. Periksa log proses.")
        try:
            for url in (BACKEND + "/ready", FRONTEND):
                with urlopen(url, timeout=1):
                    pass
            return
        except OSError:
            sleep(.25)
    raise SystemExit("Backend/frontend lokal tidak siap dalam 60 detik.")


def verify(frontend, output, env, directory, specs, headed):
    output.mkdir(parents=True, exist_ok=True)
    env["PIKETOPT_SCREENSHOT_DIR"] = str(output)
    config = Path(directory) / "playwright.config.ts"
    js = json.dumps
    config.write_text(
        f"import original from {js(str(frontend / 'playwright.config.ts'))};\n"
        f"export default {{ ...original, testDir: {js(str(frontend / 'e2e'))}, "
        f"outputDir: {js(str(Path(directory) / 'test-results'))}, "
        f"timeout: 240000, expect: {{ timeout: 15000 }}, "
        f"use: {{ ...original.use, baseURL: {js(FRONTEND)} }} }};\n",
        encoding="utf-8",
    )
    command = ["npm", "run", "e2e", "--", "--config", str(config)]
    if headed:
        command.append("--headed")
    return subprocess.call([*command, *specs], cwd=frontend, env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, default=Path("submission-screenshots"))
    parser.add_argument("--manual", action="store_true", help="Buka aplikasi lokal tanpa menjalankan Playwright.")
    parser.add_argument("--spec", choices=SPECS, action="append", help="Jalankan ulang skenario tertentu.")
    parser.add_argument("--headed", action="store_true", help="Tampilkan Chromium saat verifikasi.")
    args = parser.parse_args()
    env = settings(args.manual)
    frontend = ROOT / "frontend"
    with ExitStack() as cleanup:
        directory = cleanup.enter_context(tempfile.TemporaryDirectory(prefix="piketopt-submission-"))
        services = []
        for command, cwd in (([sys.executable, "-m", "frontend.e2e.demo_server"], ROOT),
                             (["npm", "run", "dev", "--", "--strictPort"], frontend)):
            process = subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True)
            cleanup.callback(stop, process)
            services.append(process)
        wait_ready(services)
        print(f"Demo lokal siap di {FRONTEND}", flush=True)
        if args.manual:
            while all(process.poll() is None for process in services):
                sleep(.5)
            return 1
        return verify(frontend, args.screenshots.resolve(), env, directory, args.spec or SPECS, args.headed)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
