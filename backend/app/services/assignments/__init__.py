"""Reservation, replacement and response transitions share the caller's transaction."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text
from sqlalchemy.exc import DBAPIError

from app.ai.conflict_detection import policy
from app.ai.recommendation import disposition
from app.services import matching

Data = dict[str, Any]


def offers(
    conn: Connection, *, version: UUID | None = None, offer: UUID | None = None
) -> list[Data]:
    rows = conn.execute(
        text("""
      SELECT id,version_id,mode,title,abstract,expires,deadline,created_at,accepted_at,
        CASE WHEN acting_role()='editor' THEN reviewer END AS reviewer,
        CASE WHEN acting_role()='editor' THEN reviewer_name END AS reviewer_name,
        CASE WHEN state='pending' AND expires<=clock_timestamp() THEN 'expired'
          WHEN state IN ('pending','accepted') AND offer_valid(id,:policy) IS NOT TRUE THEN 'revoked'
          ELSE state END AS state,
        CASE WHEN acting_role()='editor' OR state IN ('declined','conflict') THEN reason END AS reason
      FROM review_offers WHERE version_id=coalesce(:v,version_id) AND id=coalesce(:id,id)
      ORDER BY created_at DESC,id
    """),
        {"v": version, "id": offer, "policy": policy()},
    ).mappings()
    return [dict(row) for row in rows]


def one(conn: Connection, offer: UUID) -> Data:
    items = offers(conn, offer=offer)
    if not items:
        raise HTTPException(404, "Invitation unavailable.")
    return items[0]


def transition(
    conn: Connection,
    offer: UUID,
    state: str,
    reason: str | None,
    *,
    version: UUID | None = None,
    late: bool = False,
) -> Data:
    current = conn.execute(
        text("""
      SELECT state,version_id,expires>clock_timestamp() AS timely,offer_valid(id,:policy) AS valid
      FROM review_offers WHERE id=:id AND version_id=coalesce(:v,version_id) FOR UPDATE
    """),
        {"id": offer, "policy": policy(), "v": version},
    ).first()
    if not current:
        raise HTTPException(404, "Invitation unavailable.")
    allowed = {"pending", "accepted"} if state == "revoked" else {"accepted" if late else "pending"}
    if current.state not in allowed or (current.state == "pending" and not current.timely):
        raise HTTPException(409, "This action is no longer available.")
    if state == "accepted" and not current.valid:
        raise HTTPException(409, "Eligibility changed. Contact the handling editor.")
    try:
        conn.execute(
            text("UPDATE review_offers SET state=:state,reason=:reason WHERE id=:id"),
            {"state": state, "id": offer, "reason": reason},
        )
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) == "P0001":
            raise HTTPException(409, "Invitation changed. Refresh the list.") from exc
        raise
    return one(conn, offer)


def invite(
    conn: Connection, paper: Data, run: UUID, reviewer: UUID, expires: datetime, deadline: datetime
) -> Data:
    version = paper["version_id"]
    params = {
        "v": version,
        "r": reviewer,
        "run": run,
        "expires": expires,
        "deadline": deadline,
        "policy": policy(),
        "title": paper["metadata"]["title"],
        "abstract": paper["metadata"]["abstract"],
    }
    params["mode"] = paper["mode"]
    if paper["mode"] == "double_blind":
        summary = conn.scalar(text("SELECT summary FROM blind_copies WHERE version_id=:v"), params)
        if not summary:
            raise HTTPException(409, "Double-blind invitations require a cleared anonymous copy.")
        params.update(title="Anonymous submission", abstract=summary)
    if deadline <= expires or not conn.scalar(text("SELECT :expires>clock_timestamp()"), params):
        raise HTTPException(422, "Expiry must be in the future and before the review deadline.")
    if not conn.scalar(text("SELECT lock_review_capacity(:v,:r)"), params):
        raise HTTPException(409, "This reviewer is unavailable.")
    conn.execute(
        text("""
      UPDATE review_offers SET state='expired',reason='Invitation expired'
        WHERE version_id=:v AND reviewer=:r AND state='pending' AND expires<=clock_timestamp()
    """),
        params,
    )
    job = matching.lookup(conn, key=run)
    if not job or job["version_id"] != version or job["status"] != "succeeded":
        raise HTTPException(409, "Use a successful ranking for this version.")
    report = matching.report(conn, job)
    selected = next((r for r in report["candidates"] if r["id"] == str(reviewer)), None)
    if not selected or selected["state"] != "eligible" or not selected["ranks"]:
        raise HTTPException(409, "Choose an eligible reviewer with score evidence.")
    # Check eligibility again under the profile lock even if an old ranking was supplied.
    candidate = next(
        (r for r in matching.snapshot(conn, version)["pool"] if r["id"] == str(reviewer)), None
    )
    if not candidate or disposition(candidate)[0] != "eligible":
        raise HTTPException(409, "Eligibility or capacity changed.")
    try:
        offer = conn.execute(
            text("""
           INSERT INTO review_offers(version_id,editor,reviewer,run_id,reviewer_name,title,abstract,mode,
             expires,deadline,policy)
           VALUES(:v,principal(),:r,:run,:name,:title,:abstract,:mode,:expires,:deadline,:policy)
           RETURNING id
        """),
            {**params, "name": candidate["name"]},
        ).scalar_one()
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) in {"23505", "P0001", "23502"}:
            raise HTTPException(409, "Reservation failed. Refresh the candidate list.") from exc
        raise
    return one(conn, offer)
