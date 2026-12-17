"""Handling-editor ranking and independent verification of publication links."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field, StrictFloat
from sqlalchemy import text

from app.ai.recommendation import DEFAULT, validate_weights
from app.db import audit
from app.manuscripts import Revision, Version, expect, require
from app.schemas import Body
from app.security import DB, Actor
from app.semantic import receipt, safe
from app.services import matching
from app.services.manuscripts import paper

router = APIRouter(tags=["Reviewer recommendation"])
Data = dict[str, Any]


class Ranking(Version):
    k: int = Field(default=5, strict=True, ge=1, le=50)
    weights: dict[str, StrictFloat] = Field(default_factory=DEFAULT.copy)


class Verification(Body):
    evidence: str = Field(min_length=3, max_length=500)


@router.post("/reviewers/{reviewer}/publications/{work}/verify", status_code=201)
def verify(reviewer: UUID, work: UUID, body: Verification, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    safe(body)
    if reviewer == user.id:
        raise HTTPException(403, "An independent editor must verify this publication.")
    if len(body.evidence.strip()) < 3:
        raise HTTPException(422, "Document the source used to verify authorship.")
    saved = conn.scalar(
        text("""
        INSERT INTO publication_checks(publication_id,checked_by,evidence)
        SELECT id,principal(),:e FROM publications WHERE id=:work AND account=:r
        ON CONFLICT DO NOTHING RETURNING publication_id
    """),
        {"work": work, "r": reviewer, "e": body.evidence.strip()},
    )
    if not saved:
        raise HTTPException(409, "Publication unavailable or already checked.")
    audit(conn, user.id, "publication_verified", reviewer, str(work))
    return {"id": work, "verification": "verified"}


@router.post("/ai/manuscripts/{key}/recommend-reviewers", status_code=202)
def recommend(
    key: UUID, body: Ranking, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "editor")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Extracted")
    if item["version_id"] != body.version_id:
        raise HTTPException(409, "Select the current version.")
    try:
        validate_weights(body.weights)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return receipt(response, matching.enqueue(conn, user.id, body.version_id, body.k, body.weights))


@router.get("/versions/{version}/recommendations")
def latest(version: UUID, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    if not conn.scalar(text("SELECT 1 FROM extractions WHERE version_id=:v"), {"v": version}):
        raise HTTPException(404, "Extraction unavailable.")
    job = matching.lookup(conn, version=version)
    if not job or job["status"] != "succeeded":
        return {"job": job}
    try:
        return matching.report(conn, job)
    except HTTPException as exc:
        if exc.status_code != 409:
            raise
        return {"job": None, "stale": True}
