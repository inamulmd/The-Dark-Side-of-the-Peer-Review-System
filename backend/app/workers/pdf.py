"""Short leases around one isolated, offline PDF parser invocation per job."""

import json
import logging
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from hashlib import sha256
from threading import Event, Thread
from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from sqlalchemy import Connection, text

from app.ai.conflict_detection import policy
from app.db import transaction
from app.services.manuscripts import complete
from app.workers import matching, review, semantic


def parse(data: bytes, kind: str) -> dict[str, Any]:
    name = f"peerlens-pdf-{uuid4().hex}"
    try:
        result = subprocess.run(
            [
                "docker",
                "run",
                "--pull=never",
                "--name",
                name,
                "--rm",
                "-i",
                "--network=none",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--pids-limit=32",
                "--memory=384m",
                "--memory-swap=384m",
                "--cpus=1",
                "peerlens-parser:phase4",
                kind,
            ],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=60,
            check=True,
        )
        reply = json.loads(result.stdout)
        # PostgreSQL JSONB cannot represent embedded NULs or unpaired surrogates.
        if not isinstance(reply, dict) or b"\\u0000" in result.stdout:
            return {"error": "invalid_pdf"}
        json.dumps(reply, ensure_ascii=False).encode()
        return reply
    except subprocess.TimeoutExpired:
        with suppress(OSError, subprocess.SubprocessError):
            subprocess.run(["docker", "rm", "-f", name], timeout=8, capture_output=True)
        return {"error": "timeout"}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"error": "parser_unavailable"}


def worker(conn: Connection) -> None:
    conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))


def run_once() -> bool:
    with transaction() as conn:
        worker(conn)
        claimed = conn.execute(
            text("""
          WITH next_job AS (
            SELECT id FROM pdf_jobs WHERE status IN ('queued','running')
            AND (lease_until IS NULL OR lease_until<now())
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
          )
          UPDATE pdf_jobs j SET status='running',attempts=attempts+1,
            lease_until=now()+interval '90 seconds' FROM next_job n
            WHERE j.id=n.id RETURNING j.id
        """)
        ).first()
        if not claimed:
            return False
        job = dict(
            conn.execute(
                text("""
          SELECT j.id,v.paper,j.version_id,j.attempts,j.kind,j.document_id,j.checksum,
                 coalesce(j.pending,d.content) AS data
          FROM pdf_jobs j JOIN versions v ON v.id=j.version_id
          LEFT JOIN documents d ON d.id=j.document_id WHERE j.id=:id
        """),
                {"id": claimed.id},
            )
            .mappings()
            .one()
        )
    if job["attempts"] > 3:
        result = {"error": "timeout"}
    elif not job["data"] or sha256(job["data"]).hexdigest() != job["checksum"]:
        result = {"error": "checksum_mismatch"}
    else:
        result = parse(job["data"], job["kind"])
    with transaction() as conn:
        worker(conn)
        complete(conn, job, result)
    return True


def loop(stop: Event) -> None:
    while not stop.wait(1):
        try:
            with transaction() as conn:
                worker(conn)
                conn.execute(text("SELECT retire_offers(:policy)"), {"policy": policy()})
            run_once()
            if not stop.is_set():
                semantic.run_once()
            if not stop.is_set():
                matching.run_once()
        except Exception as exc:
            logging.getLogger("uvicorn.error").error("worker_failure %s", type(exc).__name__)
            stop.wait(4)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    stop = Event()
    thread = Thread(target=loop, args=(stop,), daemon=True)
    assistant = Thread(target=review.loop, args=(stop,), daemon=True)
    assistant.start()
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=2)
        assistant.join(timeout=2)
