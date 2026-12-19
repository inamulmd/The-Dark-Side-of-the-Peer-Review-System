"""Keep state transitions and their history in the caller's transaction."""

import json
from hashlib import sha256
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.db import audit

MAX_BYTES = 20 * 1024 * 1024
JOB_FIELDS = "id,version_id,kind,status,attempts,error_code,created_at,finished_at"
PAPER_FIELDS = """
 SELECT m.id,m.state,m.mode,m.revision,m.created_at,m.updated_at,
        EXISTS(SELECT FROM blind_copies WHERE version_id=v.id) AS blind_ready,
        v.id AS version_id,v.number,v.metadata,v.submitted_at,
        d.id AS document_id,d.sha256,d.pages,d.bytes,d.upload_number
 FROM manuscripts m JOIN versions v ON v.paper=m.id
 LEFT JOIN LATERAL (
     SELECT id,sha256,pages,octet_length(content) AS bytes,upload_number FROM documents
     WHERE version_id=v.id ORDER BY upload_number DESC LIMIT 1
 ) d ON true
"""


def paper(conn: Connection, key: UUID, *, lock: bool = False) -> dict[str, Any]:
    # Lock first on writes so a waiter reads fresh job state after the prior writer commits.
    if lock:
        conn.execute(text("SELECT id FROM manuscripts WHERE id=:id FOR UPDATE"), {"id": key})
    # A worker can finish between two SELECTs. Read paper and job in the same snapshot.
    row = (
        conn.execute(
            text(f"""
            SELECT current_paper.*, row_to_json(j) AS job FROM (
                {PAPER_FIELDS}
                WHERE m.id=:id ORDER BY v.number DESC LIMIT 1
            ) current_paper
            LEFT JOIN LATERAL (
                SELECT {JOB_FIELDS} FROM pdf_jobs WHERE version_id=current_paper.version_id
                  AND (acting_role()='author' OR kind='extract')
                ORDER BY created_at DESC LIMIT 1
            ) j ON true
            """),
            {"id": key},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, "Manuscript not found.")
    return dict(row)


def record(conn: Connection, item: dict[str, Any], kind: str, state: str | None = None) -> None:
    params = {"id": item["id"], "v": item["version_id"], "kind": kind, "state": state}
    conn.execute(
        text("""
      UPDATE manuscripts SET revision=revision+1,updated_at=now(),state=coalesce(:state,state)
      WHERE id=:id
    """),
        params,
    )
    conn.execute(
        text("""
      INSERT INTO manuscript_events(version_id,kind,role) VALUES (:v,:kind,acting_role())
    """),
        params,
    )
    audit(conn, conn.scalar(text("SELECT principal()")), kind, detail=str(item["id"]))


def queue(conn: Connection, item: dict[str, Any], data: bytes | None = None) -> dict[str, Any]:
    if item["job"] and item["job"]["status"] in ("queued", "running"):
        raise HTTPException(409, "Wait for the current document check to finish.")
    kind = "validate" if data is not None else "extract"
    result = (
        conn.execute(
            text(f"""
      INSERT INTO pdf_jobs(version_id,kind,document_id,checksum,pending)
      VALUES (:v,:kind,:doc,:checksum,:data) RETURNING {JOB_FIELDS}
    """),
            {
                "v": item["version_id"],
                "kind": kind,
                "data": data,
                "checksum": sha256(data).hexdigest() if data else item["sha256"],
                "doc": None if data else item["document_id"],
            },
        )
        .mappings()
        .one()
    )
    if kind == "extract":
        record(conn, item, "extraction_started", "Processing")
    else:
        record(conn, item, "upload_received")
    return dict(result)


def complete(conn: Connection, job: dict[str, Any], result: dict[str, Any]) -> None:
    # Lock in the same order as withdrawal. A superseded lease can never publish output.
    item = paper(conn, job["paper"], lock=True)
    active = conn.scalar(
        text("""
      SELECT 1 FROM pdf_jobs WHERE id=:id AND status='running' AND attempts=:attempts FOR UPDATE
    """),
        {"id": job["id"], "attempts": job["attempts"]},
    )
    if not active or item["state"] == "Withdrawn":
        return
    error = result.get("error")
    if error in ("timeout", "parser_unavailable") and job["attempts"] < 3:
        conn.execute(
            text("""
         UPDATE pdf_jobs SET status='queued',error_code=:error,
           lease_until=now()+interval '3 seconds' WHERE id=:id
        """),
            {"id": job["id"], "error": error},
        )
        record(conn, item, "parse_retry")
        return
    validate = job["kind"] == "validate"
    if error:
        record(
            conn,
            item,
            "upload_rejected" if validate else "extraction_failed",
            None if validate else "Failed",
        )
    elif validate:
        job["document_id"] = conn.scalar(
            text("""
          INSERT INTO documents(version_id,upload_number,sha256,content,pages)
          VALUES (:v,:number,:checksum,:data,:pages) RETURNING id
        """),
            {
                "v": job["version_id"],
                "number": (item["upload_number"] or 0) + 1,
                "checksum": job["checksum"],
                "data": job["data"],
                "pages": result["page_count"],
            },
        )
        record(conn, item, "upload_validated")
    else:
        conn.execute(
            text("""
          INSERT INTO extractions(job_id,version_id,document_id,sha256,evidence)
          VALUES (:id,:v,:doc,:checksum,CAST(:evidence AS jsonb))
        """),
            {
                "id": job["id"],
                "v": job["version_id"],
                "doc": job["document_id"],
                "checksum": job["checksum"],
                "evidence": json.dumps(result),
            },
        )
        record(conn, item, "extraction_completed", "Extracted")
    conn.execute(
        text("""
      UPDATE pdf_jobs SET pending=NULL,lease_until=NULL,finished_at=now(),document_id=:doc,
          error_code=:error,status=:status WHERE id=:id
    """),
        {
            "id": job["id"],
            "doc": job["document_id"],
            "error": error,
            "status": "failed" if error else "succeeded",
        },
    )
