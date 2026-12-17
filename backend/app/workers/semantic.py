"""Compute outside transactions. Edits, withdrawal and rerouting invalidate old leases."""

import json
import logging
from typing import Any

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.ai.classification import analyze, pipeline
from app.ai.embeddings import artifacts
from app.db import audit, bind_actor, transaction
from app.services.semantic import source

Data = dict[str, Any]


def authorize(conn: Connection, job: Data) -> bool:
    conn.execute(text("SELECT set_config('app.role','authentication',true)"))
    role = "editor" if job["version_id"] else "reviewer"
    if not conn.scalar(
        text("""
        SELECT 1 FROM users u JOIN user_roles r ON r.account=u.id
        WHERE u.id=:id AND r.role=:role AND u.status='active'
    """),
        {"id": job["requested_by"], "role": role},
    ):
        return False
    bind_actor(conn, job["requested_by"], role)
    return True


def run_once() -> bool:
    with transaction() as conn:
        conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))
        row = (
            conn.execute(
                text("""
            WITH target AS (
              SELECT id FROM semantic_jobs WHERE status IN ('queued','running')
                AND (lease_until IS NULL OR lease_until<now())
              ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
            )
            UPDATE semantic_jobs j SET status='running',attempts=attempts+1,
              lease_until=now()+interval '5 minutes' FROM target WHERE j.id=target.id
            RETURNING j.*
        """)
            )
            .mappings()
            .first()
        )
        if not row:
            return False
        job = dict(row)
    error = None
    report = None
    records: list[Data] = []
    try:
        with transaction() as conn:
            if not authorize(conn, job):
                raise HTTPException(403)
            data = source(conn, job["version_id"], job["reviewer"])
        if job["attempts"] > 3:
            error = "index_timeout"
        elif (
            job["fingerprint"] != artifacts.FINGERPRINT
            or job["pipeline"] != pipeline()
            or job["source_hash"] != artifacts.digest(data)
        ):
            error = "source_changed"
        else:
            report, records = analyze(data)
    except artifacts.Unavailable:
        error = "model_unavailable"
    except ValueError:
        error = "insufficient_text"
    except HTTPException:
        error = "access_changed"
    except Exception as exc:
        logging.getLogger("uvicorn.error").error("index_failure %s", type(exc).__name__)
        error = "analysis_failed"
    with transaction() as conn:
        if not authorize(conn, job):
            conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))
            error = "access_changed"
        active = conn.scalar(
            text("""
            SELECT 1 FROM semantic_jobs WHERE id=:id AND attempts=:attempts
              AND status='running' FOR UPDATE
        """),
            {"id": job["id"], "attempts": job["attempts"]},
        )
        if not active:
            return True
        if not error:
            conn.execute(
                text("""
             INSERT INTO representations(job_id,kind,ordinal,publication_id,embedding,
                                         page,section,part,start_at,end_at,quote)
             VALUES (:job,:kind,:ordinal,:publication_id,CAST(:embedding AS vector),
                     :page,:section,:part,:start_at,:end_at,:quote)
            """),
                [
                    {
                        "publication_id": None,
                        "page": None,
                        "section": None,
                        "part": None,
                        "start_at": None,
                        "end_at": None,
                        "quote": None,
                        **r,
                        "job": job["id"],
                        "embedding": json.dumps(r["embedding"]),
                    }
                    for r in records
                ],
            )
        conn.execute(
            text("""
         UPDATE semantic_jobs SET status=:status,lease_until=NULL,finished_at=now(),
             report=CAST(:report AS jsonb),error_code=:error WHERE id=:id
        """),
            {
                "id": job["id"],
                "status": "failed" if error else "succeeded",
                "error": error,
                "report": json.dumps(report) if not error else None,
            },
        )
        audit(
            conn,
            job["requested_by"],
            "index_failed" if error else "index_built",
            detail=str(job["id"]),
        )
    return True
