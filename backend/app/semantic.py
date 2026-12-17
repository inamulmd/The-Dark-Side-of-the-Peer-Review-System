"""Editor evidence search and reviewer-controlled expertise."""

import re
from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import ConfigDict, Field
from sqlalchemy import text

from app.manuscripts import Revision, Version, expect, require
from app.schemas import Body
from app.security import DB, Actor
from app.services import reviewers, semantic
from app.services.manuscripts import paper

router = APIRouter(tags=["Semantic analysis and expertise"])
Data = dict[str, Any]
Tag = Annotated[str, Field(min_length=1, max_length=90)]


class Analyze(Version):
    extraction_id: UUID


class Search(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    q: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)


class Expertise(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    interests: str = Field(default="", max_length=3000)
    expertise: list[Tag] = Field(default_factory=list, max_length=30)
    keywords: list[Tag] = Field(default_factory=list, max_length=30)
    domain_ids: list[UUID] = Field(default_factory=list, max_length=50)


class Availability(Body):
    available: bool
    capacity: int = Field(ge=0, le=100, strict=True)


class Publication(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=500)
    doi: str | None = Field(default=None, max_length=255)
    abstract: str = Field(default="", max_length=10000)
    source: str = Field(min_length=1, max_length=300)
    published: date | None = None


def safe(body: Body) -> None:
    if re.search(r"\\u0000", body.model_dump_json()):
        raise HTTPException(422, "Remove unsupported characters.")


def receipt(response: Response, job: Data) -> Data:
    response.headers["Location"] = "/api/v1/ai/jobs/" + str(job["id"])
    return job


@router.get("/reviewers/me")
def profile(conn: DB, user: Actor, response: Response) -> Data:
    require(user, "reviewer")
    item = reviewers.own(conn, user.id)
    response.headers["ETag"] = f'"{item["revision"]}"'
    return {**item, "job": semantic.lookup(conn, reviewer=user.id)}


@router.patch("/reviewers/me")
def save(
    body: Expertise, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "reviewer")
    safe(body)
    reviewers.lock(conn, user.id, revision)
    reviewers.save(conn, user.id, body.model_dump(exclude_unset=True))
    return profile(conn, user, response)


@router.patch("/reviewers/me/availability")
def availability(
    body: Availability, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "reviewer")
    reviewers.lock(conn, user.id, revision)
    if body.capacity < int(conn.scalar(text("SELECT own_occupied_slots()")) or 0):
        raise HTTPException(409, "Capacity cannot be lower than occupied slots.")
    if body.available and not body.capacity:
        raise HTTPException(422, "Choose positive capacity before joining the directory.")
    conn.execute(
        text("""
       UPDATE reviewer_profiles SET available=:available,capacity=:capacity WHERE account=principal()
    """),
        body.model_dump(),
    )
    reviewers.changed(conn, user.id, "availability_saved", invalidate=False)
    return profile(conn, user, response)


@router.post("/reviewers/me/publications", status_code=201)
def add_work(body: Publication, conn: DB, user: Actor, revision: Revision = None) -> Data:
    require(user, "reviewer")
    safe(body)
    reviewers.lock(conn, user.id, revision)
    if body.published and body.published > date.today():
        raise HTTPException(422, "Use the publication date of an existing work.")
    if (
        int(conn.scalar(text("SELECT count(*) FROM publications WHERE account=principal()")) or 0)
        >= 100
    ):
        raise HTTPException(409, "This pilot supports 100 publications per reviewer.")
    work = conn.scalar(
        text("""
        INSERT INTO publications(account,title,title_key,abstract,doi,source,published)
        VALUES (principal(),:title,:title_key,:abstract,:doi,:source,:published)
        ON CONFLICT DO NOTHING RETURNING id
    """),
        {
            **body.model_dump(),
            "title_key": reviewers.canonical(body.title),
            "doi": reviewers.doi_key(body.doi),
        },
    )
    if not work:
        raise HTTPException(409, "This title or DOI is already in your profile.")
    reviewers.changed(conn, user.id, "publication_added")
    return {"id": work, "verification": "self_reported"}


@router.delete("/reviewers/me/publications/{key}", status_code=204)
def remove_work(key: UUID, conn: DB, user: Actor, revision: Revision = None) -> None:
    require(user, "reviewer")
    reviewers.lock(conn, user.id, revision)
    if not conn.scalar(
        text("DELETE FROM publications WHERE account=principal() AND id=:id RETURNING id"),
        {"id": key},
    ):
        raise HTTPException(404, "Publication not found.")
    reviewers.changed(conn, user.id, "publication_removed")


@router.post("/reviewers/me/index", status_code=202)
def index_profile(conn: DB, user: Actor, response: Response, revision: Revision = None) -> Data:
    require(user, "reviewer")
    reviewers.lock(conn, user.id, revision)
    data = reviewers.representation(conn, user.id)
    return receipt(response, semantic.enqueue(conn, user.id, data, reviewer=user.id))


@router.get("/reviewers")
def directory(
    conn: DB,
    user: Actor,
    q: str = Query("", max_length=120),
    cursor: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> Data:
    require(user, "editor")
    if "\x00" in q:
        raise HTTPException(422, "Invalid search.")
    rows = (
        conn.execute(
            text("""
        SELECT p.account AS id,reviewer_name(p.account) AS display_name,p.interests,p.capacity,
          ARRAY(SELECT label FROM reviewer_tags WHERE account=p.account ORDER BY label) AS tags,
          (SELECT count(*) FROM publications WHERE account=p.account) AS publications
        FROM reviewer_profiles p WHERE p.available AND
          (position(lower(:q) in lower(reviewer_name(p.account)||' '||p.interests))>0
           OR EXISTS(SELECT FROM reviewer_tags t WHERE t.account=p.account
           AND position(lower(:q) in lower(t.label))>0))
        ORDER BY display_name,p.account LIMIT :limit OFFSET :cursor
    """),
            {"q": q, "limit": limit + 1, "cursor": cursor},
        )
        .mappings()
        .all()
    )
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_cursor": cursor + limit if len(rows) > limit else None,
    }


@router.get("/reviewers/{key}")
def public_profile(key: UUID, conn: DB, user: Actor) -> Data:
    require(user, "editor", "reviewer")
    if not conn.scalar(text("SELECT 1 FROM reviewer_profiles WHERE account=:id"), {"id": key}):
        raise HTTPException(404, "Profile not found.")
    item = reviewers.own(conn, key)
    if user.role == "editor":
        item["display_name"] = conn.scalar(text("SELECT reviewer_name(:id)"), {"id": key})
    return item


@router.post("/ai/manuscripts/{key}/analyze", status_code=202)
def analyze(
    key: UUID, body: Analyze, user: Actor, conn: DB, response: Response, revision: Revision = None
) -> Data:
    require(user, "editor")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Extracted")
    data = semantic.source(conn, item["version_id"], None)
    if item["version_id"] != body.version_id or data["extraction_id"] != str(body.extraction_id):
        raise HTTPException(409, "Select the current extraction.")
    return receipt(response, semantic.enqueue(conn, user.id, data, version=body.version_id))


@router.get("/versions/{version}/analysis")
def summary(version: UUID, conn: DB, user: Actor) -> Data:
    require(user, "editor")
    if not conn.scalar(text("SELECT 1 FROM extractions WHERE version_id=:v"), {"v": version}):
        raise HTTPException(404, "Extraction unavailable.")
    return {"job": semantic.lookup(conn, version=version)}


@router.post("/versions/{version}/evidence")
def evidence(version: UUID, body: Search, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    safe(body)
    if not conn.scalar(text("SELECT 1 FROM extractions WHERE version_id=:v"), {"v": version}):
        raise HTTPException(404, "Extraction unavailable.")
    return semantic.search(conn, version, body.q, body.limit)
