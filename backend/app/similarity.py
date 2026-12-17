"""Only editor-supplied material explicitly licensed for this case enters comparison."""

import json
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import ConfigDict, Field
from sqlalchemy import text

from app.ai.embeddings import artifacts
from app.ai.recommendation import canonical
from app.ai.similarity_detection import compare
from app.db import audit
from app.manuscripts import Version, require
from app.schemas import Body
from app.screening import current
from app.security import DB, Actor
from app.semantic import safe
from app.services import semantic

router = APIRouter(tags=["Passage comparison"])
Data = dict[str, Any]


class Source(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=2, max_length=500)
    source: str = Field(min_length=3, max_length=500)
    section: str = Field(min_length=1, max_length=120)
    page: int = Field(ge=1, le=100000, strict=True)
    passage: str = Field(min_length=15, max_length=2400)
    rights: str = Field(min_length=3, max_length=500)
    authorized: bool = Field(strict=True)


def corpus(conn: DB, version: UUID) -> list[Data]:
    return [
        dict(r)
        for r in conn.execute(
            text("""
        SELECT id::text AS id,title,source,section,page,passage,rights FROM comparison_sources
        WHERE version_id=:v AND revoked_at IS NULL ORDER BY id
    """),
            {"v": version},
        ).mappings()
    ]


def permitted(conn: DB, item: Data) -> tuple[list[Data], int]:
    meta = item["metadata"]
    title = semantic.effective_fields(conn, item["version_id"], meta)["title"]
    ignored = {canonical(title), canonical(meta["title"])}
    sources = corpus(conn, item["version_id"])
    allowed = [
        r
        for r in sources
        if canonical(r["title"]) not in ignored
        and canonical(r["section"]) not in {"references", "bibliography", "works cited"}
    ]
    return allowed, len(sources) - len(allowed)


@router.get("/editor/versions/{version}/sources")
def sources(version: UUID, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    current(conn, version)
    return {"items": corpus(conn, version)}


@router.post("/editor/versions/{version}/sources", status_code=201)
def add(version: UUID, body: Source, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    safe(body)
    item = current(conn, version, lock=True)
    if not body.authorized or not any(c.isalpha() for c in body.passage):
        raise HTTPException(422, "Provide text and confirm permission for this separate work.")
    all_sources = corpus(conn, version)
    if len(all_sources) >= 20 or any(s["passage"] == body.passage for s in all_sources):
        raise HTTPException(409, "Check for a duplicate excerpt or the 20-excerpt limit.")
    key = conn.scalar(
        text("""
       INSERT INTO comparison_sources(version_id,editor,title,source,section,page,passage,rights)
       VALUES(:v,principal(),:title,:source,:section,:page,:passage,:rights) RETURNING id
    """),
        {"v": version, **body.model_dump()},
    )
    if str(key) not in {s["id"] for s in permitted(conn, item)[0]}:
        raise HTTPException(422, "Exclude this manuscript, its versions and bibliography entries.")
    audit(conn, user.id, "comparison_source_added", detail=str(key))
    return {"id": key}


@router.delete("/editor/versions/{version}/sources/{key}", status_code=204)
def revoke(version: UUID, key: UUID, user: Actor, conn: DB) -> None:
    require(user, "editor")
    current(conn, version, lock=True)
    if not conn.scalar(
        text("""
       UPDATE comparison_sources SET revoked_at=now() WHERE id=:id AND version_id=:v
       AND revoked_at IS NULL RETURNING id
    """),
        {"id": key, "v": version},
    ):
        raise HTTPException(404, "Source unavailable.")
    audit(conn, user.id, "comparison_source_revoked", detail=str(key))


def index_for(conn: DB, version: UUID) -> Data:
    index = semantic.lookup(conn, version=version)
    if not index or index["status"] != "succeeded":
        raise HTTPException(409, "Build a current search index first.")
    return index


def fingerprint(index: Data, sources: list[Data]) -> str:
    return artifacts.digest(["similarity-v1", str(index["id"]), index["fingerprint"], sources])


@router.post("/ai/manuscripts/{key}/check-similarity")
def check(key: UUID, body: Version, user: Actor, conn: DB) -> Data:
    require(user, "editor")
    version = body.version_id
    item = current(conn, version, lock=True)
    if item["id"] != key:
        raise HTTPException(404, "Version unavailable.")
    index = index_for(conn, version)
    allowed, excluded = permitted(conn, item)
    if not allowed:
        raise HTTPException(409, "Comparison unavailable. Add an authorized source excerpt first.")
    signature = fingerprint(index, allowed)
    chunks = [
        dict(r)
        for r in conn.execute(
            text("""
       SELECT ordinal,page,section,part,start_at,end_at,quote,embedding::text::jsonb AS vector
       FROM representations WHERE job_id=:id AND kind='chunk' ORDER BY ordinal
    """),
            {"id": index["id"]},
        ).mappings()
    ]
    sections = semantic.source(conn, version, None)["sections"]
    try:
        result = compare(chunks, allowed, sections)
    except (artifacts.Unavailable, ValueError) as exc:
        raise HTTPException(503, "Check the local encoder and source text.") from exc
    result.update(
        version_id=str(version),
        index_id=str(index["id"]),
        encoder=index["fingerprint"],
        truncated=index["report"]["truncated"],
        excluded=excluded,
        sources=allowed,
    )
    report = conn.scalar(
        text("""
      INSERT INTO similarity_reports(version_id,editor,fingerprint,result)
      VALUES(:v,principal(),:fp,CAST(:data AS jsonb)) RETURNING id
    """),
        {"v": version, "fp": signature, "data": json.dumps(result, allow_nan=False)},
    )
    audit(conn, user.id, "similarity_checked", detail=str(report))
    return {"id": report, **result}


@router.get("/editor/versions/{version}/similarity")
def report(
    version: UUID, user: Actor, conn: DB, response: Response, download: bool = False
) -> Data:
    require(user, "editor")
    item = current(conn, version)
    signature = fingerprint(index_for(conn, version), permitted(conn, item)[0])
    row = conn.execute(
        text("""
        SELECT id,result FROM similarity_reports WHERE version_id=:v AND fingerprint=:fp
          ORDER BY created_at DESC LIMIT 1
    """),
        {"v": version, "fp": signature},
    ).first()
    if not row:
        raise HTTPException(404, "No current comparison.")
    if download:
        response.headers["Content-Disposition"] = f'attachment; filename="comparison-{row.id}.json"'
        audit(conn, user.id, "comparison_downloaded", detail=str(row.id))
    return {"id": row.id, **row.result}
