from datetime import datetime, timedelta, timezone
import sqlite3

from src.database import job_db


def test_create_and_get_ingestion_job(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()

    created = job_db.create_ingestion_job(42, "notes.txt", "/uploads/42/notes.txt")
    fetched = job_db.get_ingestion_job(created["id"], 42)

    assert fetched["status"] == "queued"
    assert fetched["filename"] == "notes.txt"
    assert fetched["chunks"] is None


def test_ingestion_job_is_isolated_by_user(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()

    created = job_db.create_ingestion_job(42, "private.pdf", "/uploads/private.pdf")

    assert job_db.get_ingestion_job(created["id"], 43) is None


def test_worker_claims_and_completes_job(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()
    created = job_db.create_ingestion_job(42, "notes.txt", "/uploads/notes.txt")

    claimed = job_db.claim_ingestion_job()

    assert claimed["id"] == created["id"]
    assert claimed["attempts"] == 0
    assert claimed["lease_token"]

    assert job_db.finish_ingestion_job(created["id"], claimed["lease_token"], 7)
    completed = job_db.get_ingestion_job(created["id"], 42)

    assert completed["status"] == "completed"
    assert completed["chunks"] == 7
    assert job_db.claim_ingestion_job() is None


def test_failed_job_can_be_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()
    created = job_db.create_ingestion_job(42, "notes.txt", "/uploads/notes.txt")

    first = job_db.claim_ingestion_job()
    assert first["id"] == created["id"]

    retry_status = job_db.fail_ingestion_job(
        created["id"], first["lease_token"], "temporary model outage", retry=True
    )
    queued = job_db.get_ingestion_job(created["id"], 42)

    assert retry_status == "queued"
    assert queued["status"] == "queued"
    assert queued["error"] == "temporary model outage"

    second = job_db.claim_ingestion_job()
    assert second["id"] == created["id"]
    assert second["attempts"] == 1

    final_status = job_db.fail_ingestion_job(
        created["id"], second["lease_token"], "permanent failure", retry=False
    )
    failed = job_db.get_ingestion_job(created["id"], 42)

    assert final_status == "failed"
    assert failed["status"] == "failed"


def test_expired_worker_lease_requeues_job(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()
    created = job_db.create_ingestion_job(42, "retry.txt", "/uploads/retry.txt")
    first = job_db.claim_ingestion_job()

    stale_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with sqlite3.connect(job_db.DATABASE_PATH) as connection:
        connection.execute(
            "UPDATE ingestion_jobs SET claimed_at = ? WHERE id = ?",
            (stale_time, created["id"]),
        )

    recovered = job_db.claim_ingestion_job(lease_seconds=60)
    assert recovered["id"] == first["id"]
    assert recovered["lease_token"] != first["lease_token"]


def test_stale_worker_cannot_finish_or_fail_reclaimed_job(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()
    created = job_db.create_ingestion_job(42, "race.txt", "/uploads/race.txt")

    stale_worker = job_db.claim_ingestion_job()
    stale_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with sqlite3.connect(job_db.DATABASE_PATH) as connection:
        connection.execute(
            "UPDATE ingestion_jobs SET claimed_at = ? WHERE id = ?",
            (stale_time, created["id"]),
        )

    current_worker = job_db.claim_ingestion_job(lease_seconds=60)
    assert current_worker["lease_token"] != stale_worker["lease_token"]

    assert not job_db.finish_ingestion_job(
        created["id"], stale_worker["lease_token"], 3
    )
    assert job_db.fail_ingestion_job(
        created["id"], stale_worker["lease_token"], "stale error", retry=False
    ) is None

    current = job_db.get_ingestion_job(created["id"], 42)
    assert current["status"] == "processing"

    assert job_db.finish_ingestion_job(
        created["id"], current_worker["lease_token"], 5
    )
    assert job_db.get_ingestion_job(created["id"], 42)["status"] == "completed"


def test_heartbeat_renews_lease_and_prevents_reclaim(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()
    created = job_db.create_ingestion_job(42, "heartbeat.txt", "/uploads/heartbeat.txt")
    claimed = job_db.claim_ingestion_job()

    stale_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with sqlite3.connect(job_db.DATABASE_PATH) as connection:
        connection.execute(
            "UPDATE ingestion_jobs SET claimed_at = ? WHERE id = ?",
            (stale_time, created["id"]),
        )

    assert job_db.renew_ingestion_job(created["id"], claimed["lease_token"])
    assert job_db.claim_ingestion_job(lease_seconds=60) is None
    assert not job_db.renew_ingestion_job(created["id"], "not-the-owner")


def test_job_database_path_uses_dotenv_configuration(tmp_path, monkeypatch):
    import importlib
    from dotenv import load_dotenv as original_load_dotenv

    previous_path = job_db.DATABASE_PATH
    configured_path = tmp_path / "custom-jobs.db"

    def fake_load_dotenv():
        monkeypatch.setenv("ATLASGPT_JOBS_DB", str(configured_path))
        return True

    monkeypatch.setattr("dotenv.load_dotenv", fake_load_dotenv)

    try:
        importlib.reload(job_db)
        assert job_db.DATABASE_PATH == configured_path
    finally:
        job_db.DATABASE_PATH = previous_path
        job_db.load_dotenv = original_load_dotenv


def test_exhausted_stale_job_is_returned_for_cleanup(tmp_path, monkeypatch):
    monkeypatch.setattr(job_db, "DATABASE_PATH", tmp_path / "jobs.db")
    job_db.init_job_db()
    created = job_db.create_ingestion_job(
        42, "stale.txt", str(tmp_path / "stale.txt")
    )

    for _ in range(3):
        claimed = job_db.claim_ingestion_job()
        assert claimed["id"] == created["id"]
        stale_time = (
            datetime.now(timezone.utc) - timedelta(hours=1)
        ).isoformat()
        with sqlite3.connect(job_db.DATABASE_PATH) as connection:
            connection.execute(
                "UPDATE ingestion_jobs SET claimed_at = ? WHERE id = ?",
                (stale_time, created["id"]),
            )

    expired = job_db.claim_ingestion_job(lease_seconds=60)
    assert expired["id"] == created["id"]
    assert expired["status"] == "failed"

    stored = job_db.get_ingestion_job(created["id"], 42)
    assert stored["status"] == "failed"


def test_existing_job_database_gets_lease_token_column(tmp_path, monkeypatch):
    database = tmp_path / "legacy-jobs.db"
    monkeypatch.setattr(job_db, "DATABASE_PATH", database)
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE ingestion_jobs (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL,
                chunks INTEGER,
                error TEXT,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                claimed_at TEXT
            )
        """)

    job_db.init_job_db()
    with sqlite3.connect(database) as connection:
        columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(ingestion_jobs)"
            )
        }
    assert "lease_token" in columns
