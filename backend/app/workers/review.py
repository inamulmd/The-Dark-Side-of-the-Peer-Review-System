"""Reauthorize before retrieval and publication. Hold no locks during generation."""

import json
import logging
from threading import Event
from time import perf_counter
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.ai import rag
from app.ai.embeddings.artifacts import digest
from app.ai.rag import Data
from app.ai.rag.validation import INSTRUCTION, validate
from app.db import audit, bind_actor, transaction
from app.integrations import providers


def fingerprint(data: Data, workflow: str = "single") -> str:
    base = digest([rag.fingerprint(data), providers.FINGERPRINT, rag.RUBRIC, "fusion-60-v1"])
    return digest([base, "team-v2"]) if workflow == "team" else base


def lock(conn: Connection, assignment: UUID) -> Data:
    conn.execute(text("SELECT id FROM review_offers WHERE id=:a FOR UPDATE"), {"a": assignment})
    return rag.source(conn, assignment)


def authorized(conn: Connection, job: Data) -> Data:
    bind_actor(conn, job["requested_by"], "reviewer")
    data = lock(conn, job["assignment_id"])
    if job["fingerprint"] != fingerprint(data, job["workflow"]) or not conn.scalar(
        text("SELECT 1 FROM review_jobs WHERE id=:id AND status='running' FOR UPDATE"), job
    ):
        raise HTTPException(404, "Source changed.")
    return data


def process(job: Data, trace: Data) -> str | None:
    a = job["assignment_id"]
    category = job["category"]
    focus = rag.RUBRIC[category]
    with transaction() as conn:
        data = authorized(conn, job)
        rows = rag.retrieve(conn, a, data, focus)
    trace["retrieval"] = [
        {
            k: r[k]
            for k in ("chunk_id", "dense", "lexical", "fusion", "cosine", "keyword", "clipped")
        }
        for r in rows
    ]
    allowed = [
        r
        for r in rows
        if not INSTRUCTION.search(r["quote"]) and (r["keyword"] > 0 or r["cosine"] >= 0.18)
    ]
    trace.update(workflow=job["workflow"], api_cost_usd=0)
    if job["workflow"] == "team":
        from app.ai.agents import run

        def recheck() -> None:
            with transaction() as db:
                authorized(db, job)

        result, error = run(category, allowed, data, trace, recheck)
        if error:
            return error
    else:
        if not allowed:
            return "insufficient_evidence"
        result = providers.generate(category, focus, [r["quote"] for r in allowed])
    used = result["used"]
    trace.update(
        model_ms=result["ms"],
        tokens=result["tokens"],
        context=[r["chunk_id"] for r in allowed[:used]],
    )
    if not used:
        return "insufficient_evidence"
    with transaction() as conn:
        data = authorized(conn, job)
        previous = conn.execute(
            text("""
            SELECT s.original->>'category' AS category,s.original->>'description' AS description,
                e.chunk_id::text AS chunk_id FROM review_suggestions s JOIN review_evidence e
                ON s.id=e.suggestion_id WHERE s.assignment_id=:a
        """),
            {"a": a},
        ).mappings()
        try:
            item = validate(
                result["text"], category, allowed[:used], data, [dict(r) for r in previous]
            )
        except ValueError:
            return "withheld"
        if not item:
            return "insufficient_evidence"
        citation = item.evidence[0]
        if not conn.scalar(
            text("""SELECT 1 FROM review_chunks WHERE assignment_id=:a AND fingerprint=:fp
                AND id=:chunk_id AND part=:part AND section=:section AND page=:page AND quote=:quote
                AND start_at=:start_at AND end_at=:end_at AND boxes=CAST(:boxes AS jsonb)"""),
            {
                **citation.model_dump(),
                "boxes": json.dumps(citation.boxes),
                "a": a,
                "fp": rag.fingerprint(data),
            },
        ):
            return "withheld"
        key = conn.scalar(
            text("""INSERT INTO review_suggestions(assignment_id,job_id,original)
                VALUES(:a,:j,CAST(:body AS jsonb)) RETURNING id"""),
            {"a": a, "j": job["id"], "body": item.model_dump_json(exclude={"evidence"})},
        )
        conn.execute(
            text("""INSERT INTO review_evidence(suggestion_id,assignment_id,chunk_id,citation)
                VALUES(:s,:a,:c,CAST(:body AS jsonb))"""),
            {"s": key, "a": a, "c": citation.chunk_id, "body": citation.model_dump_json()},
        )
        audit(conn, job["requested_by"], "suggestion_created", detail=str(key))
        finish(conn, job, None, trace)
    return None


def finish(conn: Connection, job: Data, error: str | None, trace: Data) -> None:
    conn.execute(
        text("""UPDATE review_jobs SET status=:state,finished_at=clock_timestamp(),
        error_code=:error,trace=CAST(:trace AS jsonb) WHERE id=:id AND status='running'"""),
        {
            "state": "failed" if error else "succeeded",
            "error": error,
            "trace": json.dumps(trace),
            "id": job["id"],
        },
    )


def run_once() -> bool:
    with transaction() as conn:
        conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))
        conn.execute(
            text("""UPDATE review_jobs SET status='failed',finished_at=now(),error_code='timeout'
                WHERE status='running' AND started_at<now()-interval '4 minutes'""")
        )
        job = (
            conn.execute(
                text("""WITH candidate AS (
            SELECT id FROM review_jobs WHERE status='queued' ORDER BY created_at,id LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE review_jobs j SET status='running',started_at=now() FROM candidate
            WHERE j.id=candidate.id RETURNING j.*""")
            )
            .mappings()
            .first()
        )
    if not job:
        return False
    trace: Data = {"model": providers.CONTRACT}
    start = perf_counter()
    try:
        error = process(dict(job), trace)
    except HTTPException:
        error = "closed"
    except providers.Offline:
        error = "offline"
    except Exception as exc:
        logging.getLogger("uvicorn.error").error("review_failure %s", type(exc).__name__)
        error = "unavailable"
    if error:
        trace["elapsed_ms"] = round((perf_counter() - start) * 1000)
        with transaction() as conn:
            conn.execute(text("SELECT set_config('app.role','pdf_worker',true)"))
            finish(conn, dict(job), error, trace)
    return True


def loop(stop: Event) -> None:
    while not stop.wait(2):
        try:
            run_once()
        except Exception as exc:
            logging.getLogger("uvicorn.error").error("review_worker_failure %s", type(exc).__name__)
            stop.wait(5)
