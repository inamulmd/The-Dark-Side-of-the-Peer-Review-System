"""Handling-editor diagnostics and explicit, author-visible revision requests."""

import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import Field, StringConstraints
from sqlalchemy import text

from app.ai import disagreement, reporting, revisions
from app.ai.embeddings.artifacts import digest
from app.ai.rag import Data
from app.db import audit
from app.manuscripts import Revision, expect, receipt, require
from app.schemas import Body
from app.security import DB, Actor
from app.semantic import safe
from app.services.manuscripts import paper, record

router = APIRouter(tags=["Analysis and revisions"])
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=12000)]


class Message(Body):
    text: Note


class Letter(Message):
    replies: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=4000)]
    ] = Field(default_factory=list, max_length=100)


def check_replies(conn: DB, version: UUID, body: Letter) -> str:
    expected = conn.scalar(
        text("SELECT jsonb_array_length(package->'feedback') FROM releases WHERE version_id=:v"),
        {"v": version},
    )
    if len(body.replies) != (expected or 0):
        raise HTTPException(422, "Answer each released comment in order.")
    return json.dumps(body.replies)


class Judgment(Body):
    kind: Literal["concern", "reporting", "disagreement"]
    item: Annotated[str, StringConstraints(max_length=120)]
    status: Annotated[str, StringConstraints(max_length=60)]
    reason: Note


def extracted(conn: DB, version: UUID) -> Data:
    row = (
        conn.execute(
            text("""
      SELECT v.id,v.number,v.paper,e.evidence->'sections' AS sections
      FROM versions v JOIN extractions e ON e.version_id=v.id AND e.document_id=v.submitted_document
      WHERE v.id=:v"""),
            {"v": version},
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, "Extracted version unavailable.")
    return dict(row)


def submitted(conn: DB, version: UUID) -> list[Data]:
    # Only one independent score vector per reviewer, even after repeat invitations.
    rows = conn.execute(
        text("""
        SELECT id,reviewer_name,summary,recommendation,comments,incorporated,scores FROM (
        SELECT DISTINCT ON(o.reviewer) r.id,o.reviewer_name,r.summary,r.recommendation,r.comments,r.incorporated,r.submitted_at,
          (SELECT jsonb_object_agg(criterion,value) FROM review_scores WHERE review_id=r.id) scores
        FROM reviews r JOIN review_offers o ON r.assignment_id=o.id
        WHERE o.version_id=:v AND r.attested AND r.invalidated_at IS NULL AND o.state='completed'
        ORDER BY o.reviewer,r.submitted_at DESC,r.id) x ORDER BY submitted_at,id
    """),
        {"v": version},
    ).mappings()
    return [dict(r) for r in rows if len(r["scores"] or {}) == 7]


def concerns(reviews: list[Data], decisions: dict[str, Data]) -> list[Data]:
    items = []
    for i, r in enumerate(reviews, 1):
        notes = [c["body"] for c in r["comments"] if c["audience"] == "author"] + r["incorporated"]
        for j, body in enumerate(notes or [r["summary"]]):
            key = f"{r['id']}/{j}"
            items.append(dict(key=key, reviewer=i, text=body, decision=decisions.get(key)))
    return items


def previous_id(conn: DB, v: Data) -> UUID:
    result = conn.scalar(text("SELECT id FROM versions WHERE paper=:paper AND number=:number-1"), v)
    if not result:
        raise HTTPException(409, "A previous version is required.")
    return UUID(str(result))


def decisions(conn: DB, version: UUID, kind: str) -> dict[str, Data]:
    rows = conn.execute(
        text("""SELECT DISTINCT ON(item) item,status,reason,created_at
         FROM analysis_decisions WHERE version_id=:v AND kind=:k ORDER BY item,id DESC"""),
        {"v": version, "k": kind},
    ).mappings()
    return {r["item"]: dict(r) for r in rows}


def panel_key(reviews: list[Data]) -> str:
    return digest([str(r["id"]) for r in reviews])


@router.get("/editor/versions/{version}/reporting")
def checklist(
    version: UUID, conn: DB, user: Actor, profile: reporting.Profile = "machine_learning"
) -> Data:
    require(user, "editor")
    v = extracted(conn, version)
    return reporting.assessment(v["sections"], profile, decisions(conn, version, "reporting"))


@router.get("/editor/versions/{version}/disagreement")
def scores(version: UUID, conn: DB, user: Actor) -> Data:
    require(user, "editor")
    extracted(conn, version)
    reviews = submitted(conn, version)
    key = panel_key(reviews)
    return {
        **disagreement.compare(reviews),
        "key": key,
        "decision": decisions(conn, version, "disagreement").get(key),
    }


@router.get("/editor/versions/{version}/comparison")
def differences(version: UUID, conn: DB, user: Actor) -> Data:
    require(user, "editor")
    v = extracted(conn, version)
    old = extracted(conn, previous_id(conn, v))
    rows = concerns(submitted(conn, old["id"]), decisions(conn, version, "concern"))
    letter = conn.scalar(
        text("SELECT letter FROM revision_responses WHERE version_id=:v"), {"v": version}
    )
    return revisions.compare(old["sections"], v["sections"], rows, letter or "")


@router.post("/editor/versions/{version}/judgments", status_code=201)
def decide(version: UUID, body: Judgment, conn: DB, user: Actor, revision: Revision = None) -> Data:
    require(user, "editor")
    safe(body)
    v = extracted(conn, version)
    item = paper(conn, v["paper"], lock=True)
    expect(item, revision, "Extracted")
    if version != item["version_id"]:
        raise HTTPException(409, "Use the latest version.")
    if body.kind == "reporting":
        valid = body.item in reporting.CHECKS and body.status in reporting.STATUSES
    elif body.kind == "disagreement":
        reviews = submitted(conn, version)
        valid = (
            len(reviews) >= 2
            and body.item == panel_key(reviews)
            and body.status in ("Seek another review", "No further review", "Undecided")
        )
    else:
        notes = concerns(submitted(conn, previous_id(conn, v)), {})
        valid = any(c["key"] == body.item for c in notes) and body.status in revisions.STATES
    if not valid:
        raise HTTPException(422, "Invalid assessment or review set changed. Refresh the report.")
    key = conn.scalar(
        text("""INSERT INTO analysis_decisions(version_id,editor,kind,item,status,reason)
         VALUES(:v,principal(),:kind,:item,:status,:reason) RETURNING id"""),
        {"v": version, **body.model_dump()},
    )
    audit(conn, user.id, "assessment_recorded", detail=str(key))
    return {"id": key}


@router.post("/manuscripts/{key}/request-revision")
def request_round(
    key: UUID, body: Message, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    from app.editorial import Decision, decide

    return decide(
        key, Decision(outcome="Minor revision", rationale=body.text), conn, user, revision
    )


@router.post("/manuscripts/{key}/revisions", status_code=201)
def revise(
    key: UUID, body: Letter, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "author")
    safe(body)
    item = paper(conn, key, lock=True)
    expect(item, revision, "RevisionRequested")
    version = conn.scalar(
        text("""INSERT INTO versions(paper,number,metadata)
        SELECT paper,number+1,metadata FROM versions WHERE id=:v RETURNING id"""),
        {"v": item["version_id"]},
    )
    conn.execute(
        text(
            "INSERT INTO revision_responses(version_id,letter,replies) VALUES(:v,:letter,CAST(:replies AS jsonb))"
        ),
        {
            "v": version,
            "letter": body.text,
            "replies": check_replies(conn, item["version_id"], body),
        },
    )
    conn.execute(text("UPDATE manuscripts SET mode=NULL WHERE id=:key"), {"key": key})
    record(conn, {"id": key, "version_id": version}, "revision_started", "Draft")
    return receipt(conn, key, response)


@router.patch("/manuscripts/{key}/response-letter")
def amend(
    key: UUID, body: Letter, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "author")
    safe(body)
    item = paper(conn, key, lock=True)
    expect(item, revision, "Draft")
    if item["number"] < 2:
        raise HTTPException(409, "A revised draft is required.")
    conn.execute(
        text(
            "UPDATE revision_responses SET letter=:letter,replies=CAST(:replies AS jsonb) WHERE version_id=:v"
        ),
        {
            "letter": body.text,
            "v": item["version_id"],
            "replies": check_replies(
                conn, previous_id(conn, {"paper": key, "number": item["number"]}), body
            ),
        },
    )
    record(conn, item, "response_edited")
    return receipt(conn, key, response)
