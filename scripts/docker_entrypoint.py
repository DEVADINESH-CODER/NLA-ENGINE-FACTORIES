#!/usr/bin/env python3
"""
Container entry: optional one-shot DB seed, then exec uvicorn.

Set AUTO_SEED=1 to run ``python scripts/bootstrap_db.py seed`` before the server
(requires SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD when the DB has no plants yet).
"""
from __future__ import annotations

import os
import sys
import subprocess


def main() -> None:
    raw = os.environ.get("AUTO_SEED", "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        r = subprocess.run([sys.executable, "scripts/bootstrap_db.py", "seed"], check=False)
        if r.returncode != 0:
            sys.exit(r.returncode)

    port = os.environ.get("PORT", "8000")
    workers = os.environ.get("UVICORN_WORKERS", "1").strip()
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        port,
    ]
    if workers.isdigit() and int(workers) > 1:
        cmd.extend(["--workers", workers])

    os.execvp(sys.executable, cmd)


if __name__ == "__main__":
    main()
