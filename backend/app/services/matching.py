"""Capture the permitted pool and invalidate results whenever its inputs change."""

import json
import re
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.ai.conflict_detection import policy, screen_pool
from app.ai.embeddings import artifacts
from app.ai.recommendation import METHODS, POLICY
from app.db import audit
from app.services import semantic

Data = dict[str, Any]


def snapshot(conn: Connection, version: UUID) -> Data:
    index = semantic.lookup(conn, version=version)
    if not index or index["status"] != "succeeded":
        raise HTTPException(409, "Build a search index for this version first.")
    row = conn.execute(
        text("""
      SELECT v.metadata,(v.submitted_at AT TIME ZONE 'UTC')::date AS cutoff,
             e.evidence->'sections' AS sections FROM versions v
      JOIN extractions e ON e.version_id=v.id JOIN manuscripts m ON m.id=v.paper
      WHERE v.id=:v AND m.state='Extracted'
    """),
        {"v": version},
    ).first()
    if not row:
        raise HTTPException(404, "Version unavailable.")
    fields = semantic.effective_fields(conn, version, row.metadata)
    target = {
        "title": fields["title"],
        "submitted_title": row.metadata["title"],
        "abstract": fields["abstract"],
        "keywords": [k.strip() for k in re.split(r"[,;\n]", fields["keywords"]) if k.strip()],
        "methodology": "\n".join(s["text"] for s in row.sections if s["name"] == "Methodology"),
        "cutoff": row.cutoff.isoformat(),
    }
    pool = list(conn.scalars(text("SELECT * FROM ranking_pool(:v) ORDER BY 1"), {"v": version}))
    return {
        "target": target,
        "pool": screen_pool(conn, version, row.metadata["authors"], pool),
        "screening_policy": policy(),
        "index": str(index["id"]),
        "policy": POLICY,
        "model": artifacts.FINGERPRINT,
    }


def lookup(
    conn: Connection, *, key: UUID | None = None, version: UUID | None = None
) -> Data | None:
    row = (
        conn.execute(
            text("""
      SELECT r.id,r.version_id,r.index_id,r.status,r.policy,r.source_hash,r.k,r.weights,
             r.created_at,r.finished_at,r.error_code,j.fingerprint
      FROM ranking_runs r JOIN semantic_jobs j ON j.id=r.index_id
      WHERE (r.id=:key OR r.version_id=:v) AND r.policy=:policy AND j.fingerprint=:fp
      ORDER BY r.created_at DESC LIMIT 1
    """),
            {"v": version, "key": key, "policy": POLICY, "fp": artifacts.FINGERPRINT},
        )
        .mappings()
        .first()
    )
    return {**row, "kind": "recommend"} if row else None


def enqueue(
    conn: Connection, actor: UUID, version: UUID, k: int, weights: dict[str, float]
) -> Data:
    data = snapshot(conn, version)
    checksum = artifacts.digest(data)
    previous = lookup(conn, version=version)
    if (
        previous
        and previous["status"] != "failed"
        and previous["source_hash"] == checksum
        and previous["k"] == k
        and previous["weights"] == weights
    ):
        return {**previous, "reused": True}
    key = conn.execute(
        text("""
      INSERT INTO ranking_runs(requested_by,version_id,index_id,policy,source_hash,k,weights)
      VALUES(principal(),:v,:idx,:policy,:checksum,:k,CAST(:weights AS jsonb)) RETURNING id
    """),
        {
            "v": version,
            "idx": data["index"],
            "policy": POLICY,
            "checksum": checksum,
            "k": k,
            "weights": json.dumps(weights),
        },
    ).scalar_one()
    audit(conn, actor, "ranking_requested", detail=str(key))
    return {**(lookup(conn, key=key) or {}), "reused": False}


def report(conn: Connection, job: Data) -> Data:
    data = snapshot(conn, job["version_id"])
    if artifacts.digest(data) != job["source_hash"]:
        raise HTTPException(409, "Reviewer or manuscript evidence changed. Rank reviewers again.")
    rows = [
        {**r.detail, "features": r.features}
        for r in conn.execute(
            text("""
       SELECT c.detail,f.features FROM ranking_candidates c
       LEFT JOIN ranking_features f USING (run_id,reviewer)
       WHERE c.run_id=:id ORDER BY c.reviewer
    """),
            {"id": job["id"]},
        )
    ]
    return {
        "job": job,
        "candidates": rows,
        "shortlists": {
            method: [
                item["id"]
                for item in sorted(
                    (r for r in rows if method in r["ranks"]), key=lambda r: r["ranks"][method]
                )
            ][: job["k"]]
            for method in METHODS
        },
        "cutoff": data["target"]["cutoff"],
        "fields": [
            k for k in ("title", "abstract", "keywords", "methodology") if data["target"][k]
        ],
    }


def persist(conn: Connection, job: Data, items: list[Data]) -> None:
    if not items:
        return
    conn.execute(
        text("""
        INSERT INTO ranking_candidates(run_id,reviewer,detail) VALUES (:run,:id,CAST(:data AS jsonb))
    """),
        [
            {
                "run": job["id"],
                "id": r["id"],
                "data": json.dumps(
                    {k: v for k, v in r.items() if k != "features"}, allow_nan=False
                ),
            }
            for r in items
        ],
    )
    features = [
        {"run": job["id"], "id": r["id"], "data": json.dumps(r["features"], allow_nan=False)}
        for r in items
        if "features" in r
    ]
    if features:
        conn.execute(
            text("""
          INSERT INTO ranking_features(run_id,reviewer,features) VALUES (:run,:id,CAST(:data AS jsonb))
        """),
            features,
        )
