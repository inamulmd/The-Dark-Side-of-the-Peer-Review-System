"""Leased recommendation jobs. Run inference outside the database transaction."""

import logging
from typing import Any

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.ai.embeddings import artifacts, encoder
from app.ai.recommendation import score_pool
from app.db import audit, transaction
from app.services.matching import persist, snapshot
from app.workers.semantic import authorize

Data = dict[str, Any]


def inputs(conn: Connection, job: Data) -> Data:
    if not authorize(conn, job):
        raise HTTPException(403)
    data = snapshot(conn, job["version_id"])
    if job["source_hash"] != artifacts.digest(data):
        raise HTTPException(409)
    return data


def run_once() -> bool:
    with transaction() as conn:
        conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))
        row = (
            conn.execute(
                text("""
           WITH next AS (
             SELECT id FROM ranking_runs WHERE status IN ('queued','running')
             AND (lease_until IS NULL OR lease_until<now())
             ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
           )
           UPDATE ranking_runs r SET status='running',attempts=attempts+1,
             lease_until=now()+interval '5 minutes' FROM next WHERE r.id=next.id RETURNING r.*
        """)
            )
            .mappings()
            .first()
        )
        if not row:
            return False
        job = dict(row)
    items: list[Data] = []
    error = None
    try:
        with transaction() as conn:
            data = inputs(conn, job)
        if job["attempts"] > 3:
            error = "ranking_timeout"
        else:
            items = score_pool(
                data["target"], data["pool"], job["weights"], lambda t: encoder().text(t)
            )
    except HTTPException:
        error = "source_changed"
    except artifacts.Unavailable:
        error = "model_unavailable"
    except Exception as exc:
        logging.getLogger("uvicorn.error").error("ranking_failure %s", type(exc).__name__)
        error = "ranking_failed"
    with transaction() as conn:
        conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))
        if not conn.scalar(
            text("""
            SELECT 1 FROM ranking_runs WHERE id=:id AND status='running'
              AND attempts=:attempts FOR UPDATE
        """),
            job,
        ):
            return True
        if not error:
            try:
                inputs(conn, job)
            except HTTPException:
                error = "source_changed"
        if not error:
            persist(conn, job, items)
        conn.execute(
            text(
                "SELECT set_config('app.account','',true),set_config('app.role','pdf_worker',true)"
            )
        )
        conn.execute(
            text("""
           UPDATE ranking_runs SET status=:status,error_code=:error,lease_until=NULL,finished_at=now()
           WHERE id=:id
        """),
            {"id": job["id"], "error": error, "status": "failed" if error else "succeeded"},
        )
        audit(
            conn,
            job["requested_by"],
            "ranking_failed" if error else "ranking_completed",
            detail=str(job["id"]),
        )
    return True
