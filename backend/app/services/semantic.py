"""Only a current, authorized source and model can serve evidence."""

import json
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.ai.classification import pipeline
from app.ai.embeddings import artifacts, encoder
from app.db import audit
from app.services.reviewers import representation

Data = dict[str, Any]


def source(conn: Connection, version: UUID | None, reviewer: UUID | None) -> Data:
    if reviewer:
        return representation(conn, reviewer)
    row = conn.execute(
        text("""
        SELECT e.id,e.sha256,e.evidence->'sections' AS sections,v.metadata
        FROM extractions e JOIN versions v ON v.id=e.version_id
        JOIN manuscripts m ON m.id=v.paper
        WHERE e.version_id=:v AND m.state='Extracted'
    """),
        {"v": version},
    ).first()
    if not row:
        raise HTTPException(404, "Extraction unavailable.")
    values = effective_fields(conn, version, row.metadata)
    return {
        "extraction_id": str(row.id),
        "sha256": row.sha256,
        "sections": row.sections,
        "summary": "\n".join(values.values()),
    }


def effective_fields(conn: Connection, version: UUID | None, meta: Data) -> dict[str, str]:
    values = {
        "title": meta["title"],
        "abstract": meta["abstract"],
        "keywords": ", ".join(meta["keywords"]),
    }
    for change in conn.execute(
        text("""
       SELECT field,replacement FROM corrections WHERE version_id=:v AND role='editor'
         AND field IN ('title','abstract','keywords') ORDER BY created_at,id
    """),
        {"v": version},
    ):
        values[change.field] = change.replacement
    return values


def lookup(
    conn: Connection,
    *,
    key: UUID | None = None,
    version: UUID | None = None,
    reviewer: UUID | None = None,
) -> Data | None:
    row = (
        conn.execute(
            text("""
      SELECT j.id,j.version_id,j.reviewer,j.status,j.error_code,j.created_at,j.finished_at,j.attempts,
             j.fingerprint,j.pipeline,j.source_hash,j.report, m.contract->>'repo' AS model,
             m.contract->>'revision' AS model_revision, (m.contract->>'dimension')::int AS dimensions
      FROM semantic_jobs j JOIN encoder_models m ON m.fingerprint=j.fingerprint
      WHERE (j.id=:key OR j.version_id=:v OR j.reviewer=:r) AND j.status<>'obsolete'
      AND j.fingerprint=:fp AND j.pipeline=:pipe
      ORDER BY j.created_at DESC LIMIT 1
    """),
            {
                "key": key,
                "v": version,
                "r": reviewer,
                "fp": artifacts.FINGERPRINT,
                "pipe": pipeline(),
            },
        )
        .mappings()
        .first()
    )
    if not row:
        return None
    return {**row, "kind": "analyze" if row.version_id else "profile"}


def enqueue(
    conn: Connection,
    account: UUID,
    data: Data,
    *,
    version: UUID | None = None,
    reviewer: UUID | None = None,
) -> Data:
    previous = lookup(conn, version=version, reviewer=reviewer)
    checksum = artifacts.digest(data)
    if previous and previous["status"] != "failed" and previous["source_hash"] == checksum:
        return {**previous, "reused": True}
    if reviewer and not (data["profile"].strip() or data["publications"]):
        raise HTTPException(422, "Save an interest, tag, domain or publication first.")
    params = {
        "v": version,
        "r": reviewer,
        "fp": artifacts.FINGERPRINT,
        "pipe": pipeline(),
        "checksum": checksum,
        "contract": json.dumps(artifacts.CONTRACT),
    }
    conn.execute(
        text("""
        INSERT INTO encoder_models(fingerprint,contract) VALUES (:fp,CAST(:contract AS jsonb))
        ON CONFLICT DO NOTHING
    """),
        params,
    )
    conn.execute(
        text("""
        UPDATE semantic_jobs SET status='obsolete',lease_until=NULL
        WHERE (version_id=:v OR reviewer=:r) AND status<>'obsolete'
    """),
        params,
    )
    key = conn.execute(
        text("""
        INSERT INTO semantic_jobs(requested_by,version_id,reviewer,fingerprint,pipeline,source_hash)
        VALUES (principal(),:v,:r,:fp,:pipe,:checksum) RETURNING id
    """),
        params,
    ).scalar_one()
    audit(conn, account, "semantic_index_requested", detail=str(key))
    return {**(lookup(conn, key=key) or {}), "reused": False}


def search(conn: Connection, version: UUID, query: str, limit: int) -> Data:
    current = lookup(conn, version=version)
    if not current or current["status"] != "succeeded":
        raise HTTPException(409, "Build an index for the current extraction first.")
    try:
        vector = encoder().text(query)
    except artifacts.Unavailable as exc:
        raise HTTPException(503, "The local encoder is unavailable.") from exc
    except ValueError as exc:
        raise HTTPException(422, "Enter a searchable phrase.") from exc
    rows = conn.execute(
        text("""
        SELECT r.id,r.page,r.section,r.part,r.start_at,r.end_at,r.quote,r.ordinal,
          1-(r.embedding <=> CAST(:query AS vector)) AS cosine
        FROM representations r JOIN semantic_jobs j ON j.id=r.job_id
        WHERE j.id=:job AND j.version_id=:v AND r.kind='chunk' AND j.status='succeeded'
          AND j.fingerprint=:fp AND j.pipeline=:pipe
        ORDER BY r.embedding <=> CAST(:query AS vector),r.ordinal LIMIT :limit
    """),
        {
            "v": version,
            "query": json.dumps(vector),
            "limit": limit,
            "job": current["id"],
            "fp": artifacts.FINGERPRINT,
            "pipe": pipeline(),
        },
    ).mappings()
    return {"items": [dict(r) for r in rows], "job_id": current["id"], "version_id": version}
