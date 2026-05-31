"""Точка входа для упакованного backend (PyInstaller)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _runtime_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _load_env() -> None:
    from dotenv import load_dotenv

    runtime = _runtime_dir()
    os.chdir(runtime)

    custom = os.environ.get("AI_LAB_ENV_PATH")
    if custom and Path(custom).is_file():
        load_dotenv(custom)
    load_dotenv(runtime / ".env")
    load_dotenv()


def main() -> None:
    _load_env()
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=port,
        log_level=os.environ.get("LOG_LEVEL", "info").lower(),
    )


if __name__ == "__main__":
    main()
