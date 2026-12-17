import logging
import os
import time
from pathlib import Path
from threading import Event, Thread

from src.database.job_db import (
    claim_ingestion_job,
    fail_ingestion_job,
    finish_ingestion_job,
    init_job_db,
    renew_ingestion_job,
)
from src.rag.ingest import ingest_document
from src.rag.vector_store import delete_document

LEASE_SECONDS = int(os.getenv("ATLASGPT_INGESTION_LEASE_SECONDS", "900"))
if LEASE_SECONDS < 15:
    raise RuntimeError("ATLASGPT_INGESTION_LEASE_SECONDS must be at least 15.")
HEARTBEAT_SECONDS = max(1, LEASE_SECONDS // 3)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def cleanup_failed_upload(job: dict) -> None:
    """Remove an upload and any partial vectors after terminal failure."""
    try:
        delete_document(job["filename"], job["user_id"])
    except Exception:
        logger.exception(
            "Could not remove partial vectors for failed job: id=%s",
            job["id"],
        )

    try:
        Path(job["file_path"]).unlink(missing_ok=True)
    except OSError:
        logger.exception(
            "Could not remove failed upload: id=%s",
            job["id"],
        )


def _heartbeat(job: dict, stop_event: Event, interval: int) -> None:
    while not stop_event.wait(interval):
        try:
            renewed = renew_ingestion_job(job["id"], job["lease_token"])
        except Exception:
            logger.exception("Could not renew ingestion lease: id=%s", job["id"])
            stop_event.set()
            return

        if not renewed:
            logger.error(
                "Ingestion lease ownership lost; refusing to finalize job: id=%s",
                job["id"],
            )
            stop_event.set()
            return


def _process_job(job: dict) -> None:
    stop_heartbeat = Event()
    heartbeat = Thread(
        target=_heartbeat,
        args=(job, stop_heartbeat, HEARTBEAT_SECONDS),
        name=f"ingestion-lease-{job['id'][:8]}",
        daemon=True,
    )
    heartbeat.start()

    try:
        chunks = ingest_document(job["file_path"], job["user_id"])
    except Exception as error:
        logger.exception("Ingestion job failed: id=%s", job["id"])
        stop_heartbeat.set()
        heartbeat.join()
        final_status = fail_ingestion_job(
            job["id"],
            job["lease_token"],
            str(error),
            retry=job["attempts"] < 3,
        )

        # Never clean up a file/vector set if a newer worker owns the job.
        if final_status == "failed":
            cleanup_failed_upload(job)
        elif final_status is None:
            logger.warning("Skipped stale-worker failure update: id=%s", job["id"])
        return

    stop_heartbeat.set()
    heartbeat.join()
    completed = finish_ingestion_job(job["id"], job["lease_token"], chunks)
    if not completed:
        logger.warning("Skipped stale-worker completion update: id=%s", job["id"])
        return

    logger.info(
        "Ingestion job completed: id=%s user_id=%s chunks=%d",
        job["id"], job["user_id"], chunks,
    )


def run_worker(poll_seconds: float = 2.0) -> None:
    init_job_db()
    logger.info(
        "AtlasGPT ingestion worker started (lease=%ss heartbeat=%ss)",
        LEASE_SECONDS,
        HEARTBEAT_SECONDS,
    )

    while True:
        job = claim_ingestion_job(lease_seconds=LEASE_SECONDS)
        if job is None:
            time.sleep(poll_seconds)
            continue

        if job.get("status") == "failed":
            cleanup_failed_upload(job)
            continue

        _process_job(job)


if __name__ == "__main__":
    run_worker()
