"""
Unified Single-Port FastAPI Runner (`app.py`, P1-13)
====================================================
Runs a single Uvicorn ASGI process on `$PORT` (default `8002`) serving
all REST APIs, SSE streams, and frontend assets without dual-port threading.
"""

import os
import sys
from pathlib import Path

import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "student_success_platform" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from api_server import app  # noqa: E402


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8002"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
