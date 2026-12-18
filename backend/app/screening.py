"""Professional evidence, editor adjudication and single-blind reviewer offers."""

import json
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, ConfigDict, Field
from sqlalchemy import text

from app.ai.conflict_detection import policy, screen_pool
from app.ai.recommendation import disposition
from app.config import settings
from app.db import audit
from app.manuscripts import Revision, Version, expect, require
from app.schemas import Body
from app.security import DB, Actor
from app.semantic import safe
from app.services import assignments
from app.services.manuscripts import paper

router = APIRouter(tags=["Conflicts and invitations"])
Data = dict[str, Any]
Reason = Annotated[str, Field(min_length=3, max_length=1000)]


class Link(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    reviewer: UUID
    author_index: int = Field(ge=0, strict=True)
    kind: Literal[
        "coauthor",
        "supervisor",
        "supervisee",
        "project",
        "collaboration",
        "reviewer_work",
        "author_work",
        "declaration",
    ]
    label: str = Field(min_length=1, max_length=240)
    source: Reason
    occurred: date | None = None
    ended: date | None = None
    via: str | None = Field(default=None, min_length=2, max_length=120)
    verified: bool = Field(strict=True)


class Decision(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    version_id: UUID
    reviewer: UUID
    result: Literal["confirm", "clear"]
    rationale: Reason


class Invite(Version):
    run_id: UUID
    candidate_id: UUID
    expires: AwareDatetime
    deadline: AwareDatetime


class Replacement(Invite):
    model_config = ConfigDict(str_strip_whitespace=True)
    previous_id: UUID
    reason: Reason


class Revoke(Version):
    model_config = ConfigDict(str_strip_whitespace=True)
    target_id: UUID
    reason: Reason


class Reply(Body):
    open_consent: bool = Field(default=False, strict=True)
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["accept", "decline", "conflict"]
    conflict_attestation: bool = Field(default=False, strict=True)
    reason: Reason | None = None


class Declaration(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    reason: Reason


def current(conn: DB, version: UUID, *, lock: bool = False) -> Data:
    key = conn.scalar(text("SELECT paper FROM versions WHERE id=:v"), {"v": version})
    if not key:
        raise HTTPException(404, "Version unavailable.")
    item = paper(conn, key, lock=lock)
    if item["version_id"] != version or item["state"] != "Extracted":
        raise HTTPException(409, "Use the current extracted version.")
    return item


def inspect(conn: DB, item: Data) -> list[Data]:
    version = item["version_id"]
    pool = list(conn.scalars(text("SELECT * FROM ranking_pool(:v) ORDER BY 1"), {"v": version}))
    rows = screen_pool(conn, version, item["metadata"]["authors"], pool)
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "state": disposition(r)[0],
            "reasons": disposition(r)[1],
            **r["screening"],
        }
        for r in rows
    ]


@router.get("/editor/versions/{version}/conflicts")
def conflicts(version: UUID, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    return {
        "items": inspect(conn, current(conn, version)),
        "years": settings().coauthor_years,
        "policy": policy(),
    }


@router.post("/ai/manuscripts/{key}/check-conflicts")
def check(key: UUID, body: Version, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    item = current(conn, body.version_id)
    if item["id"] != key:
        raise HTTPException(404, "Version unavailable.")
    audit(conn, user.id, "conflict_screened", detail=str(body.version_id))
    return conflicts(body.version_id, user, conn)


@router.post("/editor/versions/{version}/relationships", status_code=201)
def link(version: UUID, body: Link, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    safe(body)
    item = current(conn, version, lock=True)
    if body.author_index >= len(item["metadata"]["authors"]):
        raise HTTPException(422, "Choose a submitted author.")
    if (
        body.occurred
        and body.occurred > date.today()
        or body.ended
        and (not body.occurred or body.ended < body.occurred)
    ):
        raise HTTPException(422, "Check the relationship dates.")
    if body.kind in ("reviewer_work", "author_work") and not (
        body.via and body.occurred and body.verified
    ):
        raise HTTPException(422, "Supply a verified collaborator ID, work identifier and date.")
    if not any(r["id"] == str(body.reviewer) for r in inspect(conn, item)):
        raise HTTPException(404, "Reviewer unavailable.")
    key = conn.scalar(
        text("""
      INSERT INTO professional_links(version_id,reviewer,author_index,kind,label,via,occurred,ended,
                                     verified,source,recorded_by)
      VALUES(:v,:reviewer,:author_index,:kind,:label,:via,:occurred,:ended,:verified,:source,principal())
      RETURNING id
    """),
        {"v": version, **body.model_dump()},
    )
    audit(conn, user.id, "relationship_recorded", body.reviewer, str(key))
    return {"id": key}


@router.post("/editor/conflicts/{finding}/resolve", status_code=201)
def resolve(finding: str, body: Decision, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    safe(body)
    rows = inspect(conn, current(conn, body.version_id, lock=True))
    alert = next(
        (
            a
            for r in rows
            if r["id"] == str(body.reviewer)
            for a in r["findings"]
            if a["id"] == finding
        ),
        None,
    )
    if not alert or alert["category"] not in {"potential", "insufficient"} or alert["resolution"]:
        raise HTTPException(409, "Only current unresolved holds can be investigated.")
    key = conn.scalar(
        text("""
       INSERT INTO conflict_decisions(version_id,reviewer,finding,result,rationale,editor,evidence)
       VALUES(:version_id,:reviewer,:finding,:result,:rationale,principal(),CAST(:data AS jsonb))
       RETURNING id
    """),
        {**body.model_dump(), "finding": finding, "data": json.dumps(alert)},
    )
    audit(conn, user.id, "conflict_resolved", body.reviewer, str(key))
    return {"id": key}


def send(body: Invite, conn: DB, user: Actor, revision: Revision) -> Data:
    require(user, "editor")
    item = current(conn, body.version_id, lock=True)
    expect(item, revision, "Extracted")
    return assignments.invite(
        conn, item, body.run_id, body.candidate_id, body.expires, body.deadline
    )


@router.post("/editor/assign-reviewer", status_code=201)
def assign(body: Invite, conn: DB, user: Actor, revision: Revision = None) -> Data:
    return send(body, conn, user, revision)


@router.post("/editor/reassign-reviewer", status_code=201)
def replace(body: Replacement, conn: DB, user: Actor, revision: Revision = None) -> Data:
    safe(body)
    offer = send(body, conn, user, revision)
    assignments.transition(conn, body.previous_id, "revoked", body.reason, version=body.version_id)
    return offer


@router.post("/editor/revoke")
def revoke(body: Revoke, conn: DB, user: Actor) -> Data:
    require(user, "editor")
    safe(body)
    current(conn, body.version_id, lock=True)
    return assignments.transition(
        conn, body.target_id, "revoked", body.reason, version=body.version_id
    )


@router.get("/invitations")
def inbox(user: Actor, conn: DB, version_id: UUID | None = None) -> Data:
    require(user, "editor", "reviewer")
    return {"items": assignments.offers(conn, version=version_id)}


@router.get("/invitations/{key}")
def detail(key: UUID, user: Actor, conn: DB) -> Data:
    require(user, "editor", "reviewer")
    return assignments.one(conn, key)


@router.get("/assignments")
def active(user: Actor, conn: DB, version_id: UUID | None = None) -> Data:
    require(user, "editor", "reviewer")
    return {"items": [r for r in assignments.offers(conn, version=version_id) if r["accepted_at"]]}


@router.post("/invitations/{key}/respond")
def respond(key: UUID, body: Reply, user: Actor, conn: DB) -> Data:
    require(user, "reviewer")
    safe(body)
    if body.action == "accept" and (not body.conflict_attestation or body.reason):
        raise HTTPException(422, "Confirm that you have no known conflict before accepting.")
    if (
        body.action == "accept"
        and assignments.one(conn, key)["mode"] == "open"
        and not body.open_consent
    ):
        raise HTTPException(422, "Consent to name disclosure is required for open review.")
    if body.action == "conflict" and not body.reason:
        raise HTTPException(422, "Describe the conflict for the editor.")
    return assignments.transition(
        conn,
        key,
        {"accept": "accepted", "decline": "declined", "conflict": "conflict"}[body.action],
        body.reason,
    )


@router.post("/assignments/{key}/declare-conflict", status_code=201)
def late(key: UUID, body: Declaration, user: Actor, conn: DB) -> Data:
    require(user, "reviewer")
    safe(body)
    return assignments.transition(conn, key, "conflict", body.reason, late=True)
