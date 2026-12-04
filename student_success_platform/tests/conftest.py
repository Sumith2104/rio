"""
Shared pytest fixtures & isolated test environment configuration (PACD-RAG).
Ensures unit/integration tests use a dedicated ephemeral SQLite state database and
an isolated test JWT secret without mutating production `.env` or runtime data.
"""

import os
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = TESTS_DIR.parent
SRC_DIR = PROJECT_DIR / "src"
ROOT_DIR = PROJECT_DIR.parent

for p in (str(SRC_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Set ephemeral isolated test runtime state BEFORE modules import `state_store`
_TEST_TMP_DIR = Path(tempfile.mkdtemp(prefix="pacd_pytest_"))
os.environ.setdefault("PACD_STATE_DB_PATH", str(_TEST_TMP_DIR / "test_runtime_state.sqlite3"))
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "pacd-pytest-ephemeral-signing-secret-key-min-32-chars-2026",
)
os.environ.setdefault("PACD_EXPOSE_DEV_OTP", "false")
