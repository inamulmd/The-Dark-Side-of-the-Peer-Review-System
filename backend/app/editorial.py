"""Editor-only deliberation and explicit, idempotent author release."""

import json
import re
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field, StrictBool
from sqlalchemy import text

from app.ai.rag import Data
from app.analysis import Note, panel_key, submitted
from app.db import audit
from app.manuscripts import Revision, expect, require
from app.schemas import Body
from app.security import DB, Actor
from app.semantic import safe
from app.services.manuscripts import paper, record

router = APIRouter(tags=["Decisions"])
Outcome = Literal["Accepted", "Rejected", "Minor revision", "Major revision"]


class Decision(Body):
    outcome: Outcome
    rationale: Note
    selected: list[str] = Field(default_factory=list, max_length=100)
    panel: str | None = None


class Confirmation(Body):
    decision_id: UUID
    confirm: StrictBool


def context(
    conn: DB, key: UUID, user: Actor, revision: Revision = None, write: bool = False
) -> Data:
    require(user, "editor")
    item = paper(conn, key, lock=write)
    v = item["version_id"]
    if write:
        expect(item, revision, "Extracted")
        conn.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:v AS text),10))"), {"v": v}
        )
    reviews = submitted(conn, v)
    choices = []
    for i, r in enumerate(reviews, 1):
        name = r["reviewer_name"] if item["mode"] == "open" else f"Reviewer {i}"
        for j, body in enumerate(
            [
                r["summary"],
                *[c["body"] for c in r["comments"] if c["audience"] == "author"],
                *r["incorporated"],
            ]
        ):
            choices.append(dict(key=f"{r['id']}/{j}", label=name, body=body))
    decision = (
        conn.execute(
            text("""SELECT id,package,review_set,editor=principal() AS own
         FROM editor_decisions WHERE version_id=:v AND cancelled_at IS NULL"""),
            {"v": v},
        )
        .mappings()
        .first()
    )
    outstanding = conn.scalar(
        text(
            """SELECT count(*) FROM review_offers WHERE version_id=:v
            AND (state='accepted' OR (state='pending' AND expires>clock_timestamp()))"""
        ),
        {"v": v},
    )
    return dict(
        item=item,
        choices=choices,
        decision=dict(decision) if decision else None,
        panel=panel_key(reviews),
        count=len(reviews),
        outstanding=outstanding,
        names=[r["reviewer_name"] for r in reviews],
    )


@router.get("/manuscripts/{key}/decision")
def overview(key: UUID, conn: DB, user: Actor) -> Data:
    ctx = context(conn, key, user)
    return {k: ctx[k] for k in ("choices", "decision", "count", "outstanding", "panel")}


@router.post("/manuscripts/{key}/decision", status_code=201)
def decide(key: UUID, body: Decision, conn: DB, user: Actor, revision: Revision = None) -> Data:
    safe(body)
    ctx = context(conn, key, user, revision, True)
    item = ctx["item"]
    required = 1 if body.outcome.endswith("revision") else 2
    if ctx["decision"] or ctx["outstanding"] or ctx["count"] < required:
        raise HTTPException(
            409,
            f"Close invitations and collect {required} valid review(s) before recording a new decision.",
        )
    if body.panel is not None and body.panel != ctx["panel"]:
        raise HTTPException(409, "The submitted reviews changed. Reload first.")
    feedback = [
        dict(label=c["label"], body=c["body"]) for c in ctx["choices"] if c["key"] in body.selected
    ]
    if len(feedback) != len(body.selected):
        raise HTTPException(422, "Select distinct author-facing comments from this version.")
    contents = "\n".join([body.rationale, *[f["body"] for f in feedback]])
    if item["mode"] != "open" and (
        re.search(r"(?<![\w.+-])[\w.+-]+@[\w.-]+", contents)
        or any(name.strip() and name.lower() in contents.lower() for name in ctx["names"])
    ):
        raise HTTPException(422, "Remove identifying text or omit the affected feedback.")
    package = dict(
        outcome=body.outcome, rationale=body.rationale, feedback=feedback, version=item["number"]
    )
    decision_id = conn.scalar(
        text("""INSERT INTO editor_decisions(version_id,editor,package,review_set)
        VALUES(:v,principal(),CAST(:p AS jsonb),:panel) RETURNING id"""),
        {"v": item["version_id"], "p": json.dumps(package), "panel": ctx["panel"]},
    )
    audit(conn, user.id, "decision_recorded", detail=str(decision_id))
    return {"id": decision_id, "package": package}


@router.post("/manuscripts/{key}/decision/cancel")
def cancel(key: UUID, body: Confirmation, conn: DB, user: Actor, revision: Revision = None) -> Data:
    ctx = context(conn, key, user, revision, True)
    if not body.confirm or not ctx["decision"] or ctx["decision"]["id"] != body.decision_id:
        raise HTTPException(409, "Reload the current decision.")
    conn.execute(
        text("UPDATE editor_decisions SET cancelled_at=now() WHERE id=:id"),
        {"id": body.decision_id},
    )
    audit(conn, user.id, "decision_cancelled", detail=str(body.decision_id))
    return {"cancelled": True}


@router.post("/manuscripts/{key}/decision/release")
def release(
    key: UUID, body: Confirmation, conn: DB, user: Actor, revision: Revision = None
) -> Data:
    require(user, "editor")
    if not body.confirm:
        raise HTTPException(422, "Confirm you checked the complete author package.")
    paper(conn, key, lock=True)
    prior = conn.scalar(
        text("""SELECT package FROM releases r JOIN versions v ON r.version_id=v.id
        WHERE r.decision_id=:id AND v.paper=:key"""),
        {"key": key, "id": body.decision_id},
    )
    if prior:
        return dict(prior)
    ctx = context(conn, key, user, revision, True)
    item, d = ctx["item"], ctx["decision"]
    if (
        not d
        or d["id"] != body.decision_id
        or not d["own"]
        or d["review_set"] != ctx["panel"]
        or ctx["outstanding"]
    ):
        raise HTTPException(
            409, "The editor or reviews changed. Cancel and reassess before release."
        )
    package: Data = d["package"]
    state = package["outcome"]
    params = {
        "v": item["version_id"],
        "id": body.decision_id,
        "key": key,
        "note": package["rationale"],
    }
    conn.execute(
        text("""INSERT INTO releases(version_id,decision_id,package)
        SELECT version_id,id,package FROM editor_decisions WHERE id=:id"""),
        params,
    )
    if state.endswith("revision"):
        state = "RevisionRequested"
        conn.execute(
            text(
                "INSERT INTO revision_requests(version_id,editor,note) VALUES(:v,principal(),:note)"
            ),
            params,
        )
    conn.execute(
        text("""INSERT INTO notifications(account,role,kind)
        SELECT owner_id,'author','decision_released' FROM manuscripts WHERE id=:key"""),
        params,
    )
    record(conn, item, "decision_released", state)
    return package


@router.post("/manuscripts/{key}/archive")
def archive(key: UUID, conn: DB, user: Actor, revision: Revision = None) -> Data:
    require(user, "editor")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Accepted", "Rejected")
    record(conn, item, "archived", "Archived")
    return {"state": "Archived"}
