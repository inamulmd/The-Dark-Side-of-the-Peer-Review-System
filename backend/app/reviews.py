"""Assignment-scoped review workspace. Suggestions never modify the human draft."""

import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field, StrictBool
from sqlalchemy import Connection, text

from app.accounts import check_revision
from app.ai import rag
from app.ai.embeddings.artifacts import Unavailable
from app.ai.rag import Data
from app.db import audit
from app.integrations import providers
from app.manuscripts import Revision, require
from app.schemas import Body
from app.security import DB, Actor
from app.semantic import safe
from app.workers.review import fingerprint, lock

router = APIRouter(tags=["Reviewer workspace"])
Criterion = Literal[
    "originality",
    "methodology",
    "technical_quality",
    "writing_clarity",
    "significance",
    "experimental_evaluation",
    "reproducibility",
]
Score = Annotated[int, Field(strict=True, ge=1, le=5)]
Recommendation = Literal["accept", "minor_revision", "major_revision", "reject"]


class Assignment(Body):
    assignment_id: UUID


class Comment(Body):
    body: str = Field(min_length=1, max_length=4000)
    category: str = Field(default="general", min_length=1, max_length=50)
    audience: Literal["author", "editor"] = "author"
    chunk_id: UUID | None = None


class Draft(Body):
    summary: str = Field(default="", max_length=12000)
    private_note: str = Field(default="", max_length=6000)
    recommendation: Recommendation | None = None
    scores: dict[Criterion, Score] = Field(default_factory=dict)
    comments: list[Comment] = Field(default_factory=list, max_length=50)


class Attestation(Body):
    attest: StrictBool


class Conflict(Body):
    reason: str = Field(min_length=3, max_length=1000)


class Search(Body):
    q: str = Field(min_length=1, max_length=500)
    section: str | None = Field(default=None, min_length=1, max_length=150)


class Request(Assignment):
    workflow: Literal["single", "team"] = "single"
    categories: list[str] = Field(min_length=1, max_length=1)


class Decision(Body):
    disposition: Literal["accept", "edit", "reject"]
    edited_text: str | None = Field(default=None, max_length=4000)


def read(conn: Connection, key: UUID) -> Data:
    row = (
        conn.execute(
            text("""SELECT r.*,o.version_id,coalesce(
        (SELECT jsonb_object_agg(criterion,value) FROM review_scores WHERE review_id=r.id),'{}') AS scores
        FROM reviews r JOIN review_offers o ON o.id=r.assignment_id WHERE r.id=:id"""),
            {"id": key},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, "Review unavailable.")
    return dict(row)


def suggestions(conn: Connection, assignment: UUID) -> list[Data]:
    rows = conn.execute(
        text("""SELECT s.id,s.original,s.disposition,s.edited_text,e.citation
        FROM review_suggestions s JOIN review_evidence e ON e.suggestion_id=s.id
        WHERE s.assignment_id=:a ORDER BY e.checked_at,s.id"""),
        {"a": assignment},
    )
    return [
        {
            "id": s.id,
            **s.original,
            "disposition": s.disposition,
            "edited_text": s.edited_text,
            "evidence": [s.citation],
            "feedback": s.original["description"] + " " + s.original["improvement"],
        }
        for s in rows
    ]


def editable(conn: Connection, key: UUID, revision: str | None) -> Data:
    row = read(conn, key)
    if row["attested"]:
        raise HTTPException(409, "This review has been submitted.")
    lock(conn, row["assignment_id"])
    row = read(conn, key)
    check_revision(revision, row["revision"])
    return row


@router.get("/reviews/{key}")
def detail(key: UUID, conn: DB, user: Actor, response: Response) -> Data:
    require(user, "reviewer", "editor")
    row = read(conn, key)
    response.headers["ETag"] = f'"{row["revision"]}"'
    if row["attested"]:
        return row
    require(user, "reviewer")
    a = row["assignment_id"]
    data = rag.source(conn, a)
    latest = (
        conn.execute(
            text("""SELECT id,category,workflow,status,error_code,created_at,finished_at,
              trace->'steps' AS steps,trace->'tokens' AS tokens
        FROM review_jobs WHERE assignment_id=:a ORDER BY created_at DESC LIMIT 1"""),
            {"a": a},
        )
        .mappings()
        .first()
    )
    return {
        **row,
        "paper": data["paper"],
        "sources": {
            str(x.chunk_id): {**dict(x), "version_id": data["version_id"]}
            for x in conn.execute(
                text("""SELECT id AS chunk_id, section, page, quote, start_at, end_at
                FROM review_chunks WHERE assignment_id=:a AND id=ANY(CAST(:ids AS uuid[]))"""),
                {"a": a, "ids": [c["chunk_id"] for c in row["comments"] if c.get("chunk_id")]},
            ).mappings()
        },
        "rubric": rag.RUBRIC,
        "available": providers.available(),
        "sections": list(
            dict.fromkeys(
                s["name"]
                for s in data["sections"]
                if s["name"] not in ("References", "Front matter")
            )
        ),
        "job": dict(latest) if latest else None,
        "suggestions": suggestions(conn, a),
    }


@router.get("/reviews")
def listing(
    conn: DB, user: Actor, assignment_id: UUID | None = None, version_id: UUID | None = None
) -> Data:
    require(user, "reviewer", "editor")
    keys = conn.scalars(
        text("""SELECT r.id FROM reviews r JOIN review_offers o ON o.id=r.assignment_id
        WHERE o.version_id=coalesce(:v,o.version_id) AND r.assignment_id=coalesce(:a,r.assignment_id)
        ORDER BY r.submitted_at DESC,r.id LIMIT 100"""),
        {"v": version_id, "a": assignment_id},
    )
    return {"items": [detail(k, conn, user, Response()) for k in keys]}


@router.post("/reviews", status_code=201)
def create(body: Assignment, conn: DB, user: Actor, response: Response) -> Data:
    require(user, "reviewer")
    lock(conn, body.assignment_id)
    params = {"a": body.assignment_id}
    key = conn.scalar(text("SELECT id FROM reviews WHERE assignment_id=:a"), params)
    if not key:
        key = conn.scalar(
            text("INSERT INTO reviews(assignment_id) VALUES(:a) RETURNING id"), params
        )
        audit(conn, user.id, "review_started", detail=str(key))
    return detail(key, conn, user, response)


@router.patch("/reviews/{key}")
def save(
    key: UUID, body: Draft, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "reviewer")
    safe(body)
    row = editable(conn, key, revision)
    values = {**row, **body.model_dump(mode="json", exclude_unset=True)}
    if "comments" in body.model_fields_set:
        for c in body.comments:
            if not c.body.strip() or c.category not in {"general", *rag.RUBRIC}:
                raise HTTPException(422, "Check observation text and category.")
            if c.chunk_id and not conn.scalar(
                text("""SELECT 1 FROM review_chunks
                  WHERE id=:id AND assignment_id=:a"""),
                {"a": row["assignment_id"], "id": c.chunk_id},
            ):
                raise HTTPException(422, "Unknown source.")
        values["comments"] = [c.model_dump(mode="json") for c in body.comments]
    if "scores" in body.model_fields_set:
        conn.execute(text("DELETE FROM review_scores WHERE review_id=:id"), {"id": key})
        for criterion, score in body.scores.items():
            conn.execute(
                text("INSERT INTO review_scores VALUES(:id,:c,:s)"),
                {"id": key, "c": criterion, "s": score},
            )
    conn.execute(
        text("""UPDATE reviews SET summary=:summary,private_note=:private_note,
            recommendation=:recommendation,comments=CAST(:comments AS jsonb),revision=revision+1 WHERE id=:id"""),
        {**values, "id": key, "comments": json.dumps(values["comments"])},
    )
    audit(conn, user.id, "review_saved", detail=str(key))
    return detail(key, conn, user, response)


@router.post("/reviews/{key}/submit")
def submit(
    key: UUID,
    body: Attestation,
    conn: DB,
    user: Actor,
    response: Response,
    revision: Revision = None,
) -> Data:
    require(user, "reviewer")
    row = editable(conn, key, revision)
    if (
        not body.attest
        or not row["summary"].strip()
        or not row["recommendation"]
        or len(row["scores"]) != 7
    ):
        raise HTTPException(
            422, "Complete your summary, recommendation, seven scores and attestation."
        )
    approved = [
        s["edited_text"] or s["feedback"]
        for s in suggestions(conn, row["assignment_id"])
        if s["disposition"] in ("accept", "edit")
    ]
    conn.execute(
        text("""UPDATE reviews SET submitted_at=clock_timestamp(),attested=true,
            incorporated=CAST(:items AS jsonb),revision=revision+1 WHERE id=:id"""),
        {"id": key, "items": json.dumps(approved)},
    )
    audit(conn, user.id, "review_submitted", detail=str(key))
    return detail(key, conn, user, response)


@router.post("/reviews/{key}/declare-conflict", status_code=201)
def invalidate(key: UUID, body: Conflict, conn: DB, user: Actor, revision: Revision = None) -> Data:
    require(user, "reviewer")
    safe(body)
    if len(body.reason.strip()) < 3:
        raise HTTPException(422, "Please explain the conflict.")
    row = read(conn, key)
    check_revision(revision, row["revision"])
    if not row["attested"] or row["invalidated_at"]:
        raise HTTPException(409, "Report an active conflict through the assignment.")
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:v AS text),10))"),
        {"v": row["version_id"]},
    )
    conn.execute(
        text("""UPDATE reviews SET invalidated_at=clock_timestamp(),invalidation_reason=:r,
                  revision=revision+1 WHERE id=:id"""),
        {"id": key, "r": body.reason.strip()},
    )
    audit(conn, user.id, "review_invalidated", detail=str(key))
    return {"id": key, "invalidated": True}


@router.get("/review-chunks/{key}/page")
def page(key: UUID, user: Actor, conn: DB) -> Data:
    require(user, "reviewer")
    row = conn.execute(
        text("""SELECT assignment_id,part,page,section,start_at,end_at,quote
                           FROM review_chunks WHERE id=:id"""),
        {"id": key},
    ).first()
    if not row:
        raise HTTPException(404, "Passage unavailable.")
    data = rag.source(conn, row.assignment_id)
    section = data["sections"][row.part]
    if (
        section["name"] != row.section
        or section["page"] != row.page
        or section["text"][row.start_at : row.end_at] != row.quote
    ):
        raise HTTPException(409, "The passage changed.")
    return {
        "version_id": data["version_id"],
        "page": row.page,
        "parts": [
            {
                "section": s["name"],
                "text": s["text"],
                "start": row.start_at if i == row.part else None,
                "end": row.end_at if i == row.part else None,
            }
            for i, s in enumerate(data["sections"])
            if s["page"] == row.page
        ],
    }


@router.post("/assignments/{key}/evidence")
def search(key: UUID, body: Search, user: Actor, conn: DB) -> Data:
    require(user, "reviewer")
    safe(body)
    data = lock(conn, key)
    try:
        rows = rag.retrieve(conn, key, data, body.q, body.section)
    except Unavailable as exc:
        raise HTTPException(503, "The local search model is unavailable.") from exc
    except ValueError as exc:
        raise HTTPException(422, "Enter a searchable phrase.") from exc
    return {"items": rows}


@router.post("/ai/manuscripts/{key}/generate-review", status_code=202)
def generate(key: UUID, body: Request, conn: DB, user: Actor, response: Response) -> Data:
    require(user, "reviewer")
    data = lock(conn, body.assignment_id)
    args = {
        "a": body.assignment_id,
        "category": body.categories[0],
        "u": user.id,
        "workflow": body.workflow,
        "fp": fingerprint(data, body.workflow),
    }
    if data["paper"] != key or not conn.scalar(
        text("SELECT 1 FROM reviews WHERE assignment_id=:a"), args
    ):
        raise HTTPException(404, "Open your assigned draft first.")
    if body.categories[0] not in rag.RUBRIC:
        raise HTTPException(422, "Choose a review topic.")
    if not providers.available():
        raise HTTPException(
            503, "Local AI unavailable. You can still write and submit your review."
        )
    count, busy = conn.execute(
        text("""SELECT count(*),bool_or(status IN ('queued','running'))
             FROM review_jobs WHERE assignment_id=:a"""),
        args,
    ).one()
    if busy:
        raise HTTPException(409, "A suggestion is already in progress.")
    if count >= 28:
        raise HTTPException(429, "Assignment generation limit reached.")
    job = (
        conn.execute(
            text("""INSERT INTO review_jobs(assignment_id,category,requested_by,fingerprint,workflow)
             VALUES(:a,:category,:u,:fp,:workflow) RETURNING id,category,status,workflow"""),
            args,
        )
        .mappings()
        .one()
    )
    response.headers["Location"] = "/api/v1/ai/jobs/" + str(job.id)
    audit(conn, user.id, "suggestion_requested", detail=str(job.id))
    return dict(job)


@router.patch("/suggestions/{key}")
def decide(
    key: UUID, body: Decision, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "reviewer")
    safe(body)
    review = conn.scalar(
        text("""SELECT r.id FROM reviews r JOIN review_suggestions s
            ON r.assignment_id=s.assignment_id WHERE s.id=:id"""),
        {"id": key},
    )
    if not review:
        raise HTTPException(404, "Suggestion unavailable.")
    editable(conn, review, revision)
    if (body.disposition == "edit" and not (body.edited_text or "").strip()) or (
        body.disposition != "edit" and body.edited_text is not None
    ):
        raise HTTPException(422, "Provide revised text only for an edit.")
    conn.execute(
        text("""UPDATE review_suggestions SET disposition=:disposition,
        edited_text=:edited_text,decided_at=clock_timestamp() WHERE id=:id"""),
        {**body.model_dump(), "id": key},
    )
    conn.execute(text("UPDATE reviews SET revision=revision+1 WHERE id=:id"), {"id": review})
    audit(conn, user.id, "suggestion_" + body.disposition, detail=str(key))
    return detail(review, conn, user, response)
