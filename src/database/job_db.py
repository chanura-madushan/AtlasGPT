import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


DATABASE_PATH = Path(
    os.getenv("ATLASGPT_JOBS_DB", "data/jobs.db")
)


def _connect():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA busy_timeout=30000")
    return connection


def init_job_db():
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS ingestion_jobs (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN ('queued', 'processing', 'completed', 'failed')
                ),
                chunks INTEGER,
                error TEXT,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                claimed_at TEXT,
                lease_token TEXT
            )
        """)
        # Existing databases predate lease ownership tokens. Add the column
        # in place so deployment upgrades preserve every queued job.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(ingestion_jobs)"
            ).fetchall()
        }
        if "lease_token" not in columns:
            connection.execute(
                "ALTER TABLE ingestion_jobs ADD COLUMN lease_token TEXT"
            )
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_status_created
            ON ingestion_jobs(status, created_at)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_user_created
            ON ingestion_jobs(user_id, created_at)
        """)


def create_ingestion_job(user_id: int, filename: str, file_path: str) -> dict:
    if user_id <= 0:
        raise ValueError("user_id must be greater than zero.")
    now = datetime.now(timezone.utc).isoformat()
    job_id = uuid.uuid4().hex
    with _connect() as connection:
        connection.execute("""
            INSERT INTO ingestion_jobs
                (id, user_id, filename, file_path, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'queued', ?, ?)
        """, (job_id, user_id, filename, file_path, now, now))
    return get_ingestion_job(job_id, user_id)


def get_ingestion_job(job_id: str, user_id: int) -> dict | None:
    with _connect() as connection:
        row = connection.execute("""
            SELECT id, filename, status, chunks, error, attempts,
                   created_at, updated_at
            FROM ingestion_jobs
            WHERE id = ? AND user_id = ?
        """, (job_id, user_id)).fetchone()
    return dict(row) if row else None


def claim_ingestion_job(lease_seconds: int = 900) -> dict | None:
    now = datetime.now(timezone.utc)
    stale_before = (now - timedelta(seconds=lease_seconds)).isoformat()
    with _connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        terminal_row = connection.execute("""
            SELECT id, user_id, filename, file_path, attempts
            FROM ingestion_jobs
            WHERE status = 'processing'
                AND claimed_at < ?
                AND attempts >= 3
            ORDER BY claimed_at ASC
            LIMIT 1
        """, (stale_before,)).fetchone()

        if terminal_row is not None:
            connection.execute("""
                UPDATE ingestion_jobs
                SET status = 'failed',
                    error = 'Worker lease expired too many times.',
                    claimed_at = NULL,
                    lease_token = NULL,
                    updated_at = ?
                WHERE id = ? AND status = 'processing'
            """, (now.isoformat(), terminal_row["id"]))
            failed_job = dict(terminal_row)
            failed_job["status"] = "failed"
            return failed_job

        connection.execute("""
            UPDATE ingestion_jobs
            SET status = 'queued',
                error = 'Worker lease expired; job requeued.',
                claimed_at = NULL,
                lease_token = NULL,
                updated_at = ?
            WHERE status = 'processing'
                AND claimed_at < ?
                AND attempts < 3
        """, (now.isoformat(), stale_before))
        row = connection.execute("""
            SELECT id, user_id, filename, file_path, attempts
            FROM ingestion_jobs
            WHERE status = 'queued'
            ORDER BY created_at ASC
            LIMIT 1
        """).fetchone()
        if row is None:
            return None

        lease_token = uuid.uuid4().hex
        connection.execute("""
            UPDATE ingestion_jobs
            SET status = 'processing', attempts = attempts + 1,
                claimed_at = ?, lease_token = ?, updated_at = ?
            WHERE id = ? AND status = 'queued'
        """, (now.isoformat(), lease_token, now.isoformat(), row["id"]))
        claimed_job = dict(row)
        claimed_job["lease_token"] = lease_token
        return claimed_job


def renew_ingestion_job(job_id: str, lease_token: str) -> bool:
    """Renew a lease only while this worker still owns the job."""
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        cursor = connection.execute("""
            UPDATE ingestion_jobs
            SET claimed_at = ?, updated_at = ?
            WHERE id = ? AND status = 'processing' AND lease_token = ?
        """, (now, now, job_id, lease_token))
    return cursor.rowcount == 1


def finish_ingestion_job(job_id: str, lease_token: str, chunks: int) -> bool:
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        cursor = connection.execute("""
            UPDATE ingestion_jobs
            SET status = 'completed', chunks = ?, error = NULL,
                claimed_at = NULL, lease_token = NULL, updated_at = ?
            WHERE id = ? AND status = 'processing' AND lease_token = ?
        """, (chunks, now, job_id, lease_token))
    return cursor.rowcount == 1


def fail_ingestion_job(
    job_id: str,
    lease_token: str,
    error: str,
    retry: bool = False,
    max_attempts: int = 3,
) -> str | None:
    now = datetime.now(timezone.utc).isoformat()
    status = "queued" if retry else "failed"
    with _connect() as connection:
        cursor = connection.execute("""
            UPDATE ingestion_jobs
            SET status = CASE
                    WHEN ? = 'queued' AND attempts < ? THEN 'queued'
                    ELSE 'failed'
                END,
                error = ?, claimed_at = NULL, lease_token = NULL, updated_at = ?
            WHERE id = ? AND status = 'processing' AND lease_token = ?
        """, (status, max_attempts, error[:500], now, job_id, lease_token))
        if cursor.rowcount != 1:
            return None
        row = connection.execute(
            "SELECT status FROM ingestion_jobs WHERE id = ?",
            (job_id,),
        ).fetchone()
        return row["status"] if row else None


def has_active_ingestion_job(user_id: int, filename: str) -> bool:
    """Return whether a user's document is queued or currently processing."""
    with _connect() as connection:
        row = connection.execute("""
            SELECT 1
            FROM ingestion_jobs
            WHERE user_id = ?
                AND filename = ?
                AND status IN ('queued', 'processing')
            LIMIT 1
        """, (user_id, filename)).fetchone()
    return row is not None
