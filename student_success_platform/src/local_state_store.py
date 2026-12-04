"""
Persistent SQLite State Store (PACD-RAG)
========================================
Replaces volatile in-memory Python dicts/lists (`_active_otps`, rate-limit
counters, LMS telemetry, streaming mark events, BKT concept mastery, privacy
consents, and intervention outcome snapshots) with durable SQLite storage so
state survives restarts and works across worker processes on a single host.

Note (P1-17): For multi-container horizontal scaling, swap SQLite for Redis
or PostgreSQL; SQLite WAL mode ensures safe local multi-process persistence.
"""

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from platform_config import DATA_DIR


class LocalStateStore:
    """Thread-safe SQLite WAL persistence for operational platform state."""

    def __init__(self, db_path: Optional[Path] = None):
        resolved = Path(db_path) if db_path else Path(os.getenv("PACD_STATE_DB_PATH", str(DATA_DIR / "runtime_state.sqlite3")))
        resolved.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = resolved
        self._lock = threading.Lock()
        self._init_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_tables(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS otp_records (
                    lookup_key TEXT PRIMARY KEY,
                    user_json TEXT NOT NULL,
                    otp_hmac TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rate_limits (
                    bucket_key TEXT NOT NULL,
                    ts REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_rl_bucket ON rate_limits(bucket_key, ts);

                CREATE TABLE IF NOT EXISTS privacy_consents (
                    srn TEXT PRIMARY KEY,
                    ai_tutor_consent INTEGER NOT NULL DEFAULT 1,
                    analytics_consent INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS lms_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_srn TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_lms_srn ON lms_events(student_srn, course_id);

                CREATE TABLE IF NOT EXISTS stream_events (
                    event_id TEXT PRIMARY KEY,
                    student_srn TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversation_sessions (
                    session_id TEXT PRIMARY KEY,
                    student_srn TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    session_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notifications_store (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_srn TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS bkt_mastery (
                    student_srn TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    concept_id TEXT NOT NULL,
                    p_mastery REAL NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    correct_count INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (student_srn, course_id, concept_id)
                );

                CREATE TABLE IF NOT EXISTS intervention_outcomes (
                    outcome_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    intervention_id INTEGER,
                    srn TEXT NOT NULL,
                    course_id TEXT NOT NULL,
                    faculty_id TEXT NOT NULL,
                    intervention_type TEXT NOT NULL,
                    baseline_risk_prob REAL NOT NULL,
                    followup_risk_prob REAL,
                    risk_delta REAL,
                    baseline_attendance REAL,
                    followup_attendance REAL,
                    status TEXT NOT NULL DEFAULT 'BASELINE_RECORDED',
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    rescored_at TEXT
                );
                """
            )

    # --- OTP & Rate Limiting ---
    def save_otp(self, keys: List[str], user: Dict[str, Any], otp_hmac: str, expires_at: float) -> None:
        now = time.time()
        user_json = json.dumps(user)
        with self._lock, self._connect() as conn:
            for k in keys:
                if k:
                    conn.execute(
                        """
                        INSERT INTO otp_records(lookup_key, user_json, otp_hmac, expires_at, attempts, created_at)
                        VALUES (?, ?, ?, ?, 0, ?)
                        ON CONFLICT(lookup_key) DO UPDATE SET
                            user_json=excluded.user_json,
                            otp_hmac=excluded.otp_hmac,
                            expires_at=excluded.expires_at,
                            attempts=0,
                            created_at=excluded.created_at
                        """,
                        (k.lower(), user_json, otp_hmac, expires_at, now),
                    )

    def get_otp(self, key: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM otp_records WHERE lookup_key = ?", (key.lower(),)).fetchone()
            if not row:
                return None
            return {
                "lookup_key": row["lookup_key"],
                "user": json.loads(row["user_json"]),
                "otp_hmac": row["otp_hmac"],
                "expires_at": float(row["expires_at"]),
                "attempts": int(row["attempts"]),
            }

    def increment_otp_attempts(self, keys: List[str]) -> int:
        new_attempts = 1
        with self._lock, self._connect() as conn:
            for k in keys:
                if k:
                    conn.execute("UPDATE otp_records SET attempts = attempts + 1 WHERE lookup_key = ?", (k.lower(),))
            row = conn.execute("SELECT attempts FROM otp_records WHERE lookup_key = ?", (keys[0].lower(),)).fetchone()
            if row:
                new_attempts = int(row["attempts"])
        return new_attempts

    def delete_otp(self, keys: List[str]) -> None:
        with self._lock, self._connect() as conn:
            for k in keys:
                if k:
                    conn.execute("DELETE FROM otp_records WHERE lookup_key = ?", (k.lower(),))

    def check_and_record_rate_limit(self, bucket_key: str, max_requests: int, window_sec: int, record_hit: bool = True) -> bool:
        """Returns True if allowed, False if rate limit exceeded."""
        now = time.time()
        cutoff = now - window_sec
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM rate_limits WHERE bucket_key = ? AND ts < ?", (bucket_key, cutoff))
            cnt = conn.execute("SELECT COUNT(*) FROM rate_limits WHERE bucket_key = ?", (bucket_key,)).fetchone()[0]
            if cnt >= max_requests:
                return False
            if record_hit:
                conn.execute("INSERT INTO rate_limits(bucket_key, ts) VALUES (?, ?)", (bucket_key, now))
            return True

    def record_rate_hit(self, bucket_key: str, window_sec: int) -> None:
        now = time.time()
        cutoff = now - window_sec
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM rate_limits WHERE bucket_key = ? AND ts < ?", (bucket_key, cutoff))
            conn.execute("INSERT INTO rate_limits(bucket_key, ts) VALUES (?, ?)", (bucket_key, now))

    # --- Privacy Consents (DPDP Act 2023) ---
    def set_privacy_consent(self, srn: str, ai_tutor_consent: bool, analytics_consent: bool, updated_at: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO privacy_consents(srn, ai_tutor_consent, analytics_consent, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(srn) DO UPDATE SET
                    ai_tutor_consent=excluded.ai_tutor_consent,
                    analytics_consent=excluded.analytics_consent,
                    updated_at=excluded.updated_at
                """,
                (srn.upper(), int(ai_tutor_consent), int(analytics_consent), updated_at),
            )

    def get_privacy_consent(self, srn: str) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM privacy_consents WHERE srn = ?", (srn.upper(),)).fetchone()
            if not row:
                return {"srn": srn.upper(), "ai_tutor_consent": True, "analytics_consent": True, "updated_at": None, "default": True}
            return {
                "srn": row["srn"],
                "ai_tutor_consent": bool(row["ai_tutor_consent"]),
                "analytics_consent": bool(row["analytics_consent"]),
                "updated_at": row["updated_at"],
                "default": False,
            }

    # --- LMS & Stream Events ---
    def append_lms_event(self, event: Dict[str, Any]) -> int:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO lms_events(student_srn, course_id, event_type, metadata_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (event["student_srn"], event["course_id"], event["event_type"], json.dumps(event.get("metadata", {})), event["timestamp"]),
            )
            return conn.execute("SELECT COUNT(*) FROM lms_events WHERE student_srn = ?", (event["student_srn"],)).fetchone()[0]

    def get_lms_events(self, student_srn: str, course_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if course_id:
                rows = conn.execute(
                    "SELECT * FROM lms_events WHERE student_srn = ? AND course_id = ? ORDER BY id ASC",
                    (student_srn, course_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM lms_events WHERE student_srn = ? ORDER BY id ASC",
                    (student_srn,),
                ).fetchall()
            return [
                {
                    "student_srn": r["student_srn"],
                    "course_id": r["course_id"],
                    "event_type": r["event_type"],
                    "metadata": json.loads(r["metadata_json"]),
                    "timestamp": r["created_at"],
                }
                for r in rows
            ]

    def append_stream_event(self, event_record: Dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO stream_events(event_id, student_srn, course_id, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (event_record["event_id"], event_record["student_srn"], event_record["course_id"], json.dumps(event_record), event_record["timestamp"]),
            )

    # --- Conversation Sessions ---
    def save_session(self, session_data: Dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO conversation_sessions(session_id, student_srn, course_id, session_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    session_json=excluded.session_json,
                    updated_at=excluded.updated_at
                """,
                (session_data["session_id"], session_data["student_srn"], session_data["course_id"], json.dumps(session_data), session_data["last_active"]),
            )

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT session_json FROM conversation_sessions WHERE session_id = ?", (session_id,)).fetchone()
            return json.loads(row["session_json"]) if row else None

    # --- Notifications ---
    def add_notification(self, srn: str, notif: Dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO notifications_store(student_srn, payload_json, created_at) VALUES (?, ?, ?)",
                (srn.upper(), json.dumps(notif), notif.get("timestamp", "")),
            )

    def get_notifications(self, srn: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM notifications_store WHERE student_srn = ? ORDER BY id DESC LIMIT ?",
                (srn.upper(), limit),
            ).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    # --- BKT Concept Mastery (Feature F2) ---
    def upsert_bkt_mastery(self, srn: str, course_id: str, concept_id: str, p_mastery: float, is_correct: bool, updated_at: str) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT attempts, correct_count FROM bkt_mastery WHERE student_srn = ? AND course_id = ? AND concept_id = ?",
                (srn.upper(), course_id, concept_id),
            ).fetchone()
            attempts = (int(row["attempts"]) if row else 0) + 1
            correct_count = (int(row["correct_count"]) if row else 0) + (1 if is_correct else 0)
            conn.execute(
                """
                INSERT INTO bkt_mastery(student_srn, course_id, concept_id, p_mastery, attempts, correct_count, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_srn, course_id, concept_id) DO UPDATE SET
                    p_mastery=excluded.p_mastery,
                    attempts=excluded.attempts,
                    correct_count=excluded.correct_count,
                    updated_at=excluded.updated_at
                """,
                (srn.upper(), course_id, concept_id, float(p_mastery), attempts, correct_count, updated_at),
            )
            return {
                "student_srn": srn.upper(),
                "course_id": course_id,
                "concept_id": concept_id,
                "p_mastery": round(float(p_mastery), 4),
                "attempts": attempts,
                "correct_count": correct_count,
                "updated_at": updated_at,
            }

    def get_bkt_mastery_map(self, srn: str, course_id: str) -> Dict[str, Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM bkt_mastery WHERE student_srn = ? AND course_id = ?",
                (srn.upper(), course_id),
            ).fetchall()
            return {
                r["concept_id"]: {
                    "p_mastery": round(float(r["p_mastery"]), 4),
                    "attempts": int(r["attempts"]),
                    "correct_count": int(r["correct_count"]),
                    "updated_at": r["updated_at"],
                }
                for r in rows
            }

    # --- Intervention Outcome Loop (Feature F3) ---
    def record_intervention_baseline(
        self,
        srn: str,
        course_id: str,
        faculty_id: str,
        intervention_type: str,
        baseline_risk_prob: float,
        baseline_attendance: float,
        notes: str,
        created_at: str,
        intervention_id: Optional[int] = None,
    ) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO intervention_outcomes(
                    intervention_id, srn, course_id, faculty_id, intervention_type,
                    baseline_risk_prob, baseline_attendance, status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'BASELINE_RECORDED', ?, ?)
                """,
                (intervention_id, srn.upper(), course_id, faculty_id, intervention_type, baseline_risk_prob, baseline_attendance, notes, created_at),
            )
            return int(cur.lastrowid)

    def rescore_intervention_outcome(
        self,
        outcome_id: int,
        followup_risk_prob: float,
        followup_attendance: float,
        rescored_at: str,
    ) -> Optional[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM intervention_outcomes WHERE outcome_id = ?", (outcome_id,)).fetchone()
            if not row:
                return None
            delta = round(float(followup_risk_prob) - float(row["baseline_risk_prob"]), 4)
            status = "IMPROVED" if delta < -0.02 else ("WORSENED" if delta > 0.02 else "UNCHANGED")
            conn.execute(
                """
                UPDATE intervention_outcomes
                SET followup_risk_prob = ?, risk_delta = ?, followup_attendance = ?, status = ?, rescored_at = ?
                WHERE outcome_id = ?
                """,
                (followup_risk_prob, delta, followup_attendance, status, rescored_at, outcome_id),
            )
            updated = conn.execute("SELECT * FROM intervention_outcomes WHERE outcome_id = ?", (outcome_id,)).fetchone()
            return dict(updated)

    def list_intervention_outcomes(self, srn: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if srn:
                rows = conn.execute("SELECT * FROM intervention_outcomes WHERE srn = ? ORDER BY outcome_id DESC", (srn.upper(),)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM intervention_outcomes ORDER BY outcome_id DESC").fetchall()
            return [dict(r) for r in rows]


state_store = LocalStateStore()
