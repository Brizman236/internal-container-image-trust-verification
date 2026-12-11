"""Démarrage local des trois services, sans Docker.

Utilisation :
    python -m scripts.dev
    python scripts/dev.py
"""

from __future__ import annotations

import os
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def ensure_env_file() -> None:
    env_path = PROJECT_ROOT / ".env"
    example_path = PROJECT_ROOT / ".env.example"
    if env_path.exists():
        return
    if not example_path.exists():
        env_path.write_text(
            f"INTERNAL_JWT_SECRET={secrets.token_urlsafe(48)}\n", encoding="utf-8"
        )
        return

    content = example_path.read_text(encoding="utf-8")
    content = re.sub(
        r"^INTERNAL_JWT_SECRET=.*$",
        f"INTERNAL_JWT_SECRET={secrets.token_urlsafe(48)}",
        content,
        flags=re.MULTILINE,
    )
    env_path.write_text(content, encoding="utf-8")
    print("Fichier .env créé avec un secret interne aléatoire.")


def _pump_output(stream, prefix: str) -> None:
    try:
        for line in iter(stream.readline, ""):
            if not line:
                break
            print(f"{prefix} {line.rstrip()}", flush=True)
    finally:
        stream.close()


def main() -> None:
    ensure_env_file()

    from scripts.init_db import init_all
    from scripts.seed import seed
    from service_requests import db as requests_db
    from shared.config import get_settings

    settings = get_settings()
    init_all(settings)
    if requests_db.count_users(settings) == 0:
        seed(settings)

    services = [
        ("requests", "service_requests.main:create_app", settings.requests_port),
        ("documents", "service_documents.main:create_app", settings.documents_port),
        (
            "notifications",
            "service_notifications.main:create_app",
            settings.notifications_port,
        ),
    ]

    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(PROJECT_ROOT)
    processes: list[tuple[str, subprocess.Popen[str]]] = []
    stop_event = threading.Event()

    def shutdown(*_: object) -> None:
        stop_event.set()
        for _, process in processes:
            if process.poll() is None:
                process.terminate()

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    print("Démarrage des services :")
    for name, target, port in services:
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            target,
            "--factory",
            "--host",
            settings.service_host,
            "--port",
            str(port),
        ]
        process = subprocess.Popen(
            command,
            cwd=PROJECT_ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        processes.append((name, process))
        thread = threading.Thread(
            target=_pump_output,
            args=(process.stdout, f"[{name}]"),
            daemon=True,
        )
        thread.start()
        print(f"  - {name}: http://{settings.service_host}:{port}")

    print("")
    print(f"Interface : http://127.0.0.1:{settings.requests_port}/login")
    print("Comptes de démonstration : alice, bob, charlie")
    print("Arrêt : Ctrl+C")
    print("")

    try:
        while not stop_event.is_set():
            for name, process in processes:
                return_code = process.poll()
                if return_code is not None:
                    print(f"[{name}] processus arrêté (code {return_code}).")
                    shutdown()
                    break
            time.sleep(0.4)
    finally:
        shutdown()
        for _, process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
