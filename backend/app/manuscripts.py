"""Role-scoped manuscript intake, routing, and document evidence."""

import re
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Form, Header, HTTPException, Query, Response, UploadFile
from pydantic import ConfigDict, EmailStr, Field
from sqlalchemy import text

from app.accounts import check_revision
from app.ai.conflict_detection import policy
from app.db import audit
from app.schemas import Body
from app.security import DB, Actor, Admin
from app.services import matching, semantic
from app.services.manuscripts import JOB_FIELDS, MAX_BYTES, PAPER_FIELDS, paper, queue, record

router = APIRouter(tags=["Manuscripts"])
Revision = Annotated[str | None, Header(alias="If-Match")]
Data = dict[str, Any]


class Contributor(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(max_length=160)
    email: EmailStr | Literal[""]
    affiliation: str = Field(max_length=300)


class Metadata(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(default="", max_length=500)
    abstract: str = Field(default="", max_length=10000)
    authors: list[Contributor] = Field(default_factory=list, max_length=100)
    keywords: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(
        default_factory=list, max_length=50
    )
    domain_ids: list[UUID] = Field(default_factory=list, max_length=50)


class Version(Body):
    version_id: UUID


class Extract(Version):
    document_id: UUID


class Screen(Body):
    manuscript_id: UUID
    mode: Literal["single_blind", "double_blind", "open"]


class Route(Body):
    manuscript_id: UUID
    editor_id: UUID


class Withdrawal(Body):
    confirm: Literal[True]


class Correction(Body):
    model_config = ConfigDict(str_strip_whitespace=True)
    field: Literal["title", "byline", "abstract", "keywords"]
    replacement: str = Field(min_length=1, max_length=10000)
    reason: str = Field(min_length=1, max_length=1000)


def require(user: Actor, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(403, "Switch to an authorized workspace.")


def validate(conn: DB, body: Metadata, submit: bool = False) -> str:
    if "\\u0000" in body.model_dump_json():
        raise HTTPException(422, "Remove unsupported characters.")
    count = conn.scalar(
        text("SELECT count(*) FROM domains WHERE id=ANY(:ids) AND active"), {"ids": body.domain_ids}
    )
    if count != len(body.domain_ids):
        raise HTTPException(422, "Select distinct, active research domains.")
    if submit:
        if not all((body.title, body.abstract, body.authors, body.keywords, body.domain_ids)):
            raise HTTPException(422, "Complete the title, abstract, authors, keywords and domains.")
        emails = {a.email.lower() for a in body.authors}
        if len(emails) != len(body.authors) or any(
            not (a.name and a.email and a.affiliation) for a in body.authors
        ):
            raise HTTPException(
                422, "Provide a name, unique email and affiliation for each author."
            )
        if conn.scalar(text("SELECT lower(email) FROM users WHERE id=principal()")) not in emails:
            raise HTTPException(422, "Include your account email in the author list.")
    return body.model_dump_json()


def expect(item: Data, revision: Revision, *states: str) -> None:
    check_revision(revision, item["revision"])
    if item["state"] not in states:
        raise HTTPException(409, "This action is unavailable at the current stage.")


def receipt(conn: DB, key: UUID, response: Response) -> Data:
    item = paper(conn, key)
    response.headers["ETag"] = f'"{item["revision"]}"'
    return item


@router.post("/manuscripts", status_code=201)
def create(body: Metadata, user: Actor, conn: DB, response: Response) -> Data:
    require(user, "author")
    key = conn.execute(
        text("INSERT INTO manuscripts(owner_id) VALUES (principal()) RETURNING id")
    ).scalar_one()
    v = conn.execute(
        text("""
        INSERT INTO versions(paper,number,metadata) VALUES (:id,1,CAST(:data AS jsonb)) RETURNING id
    """),
        {"id": key, "data": validate(conn, body)},
    ).scalar_one()
    record(conn, {"id": key, "version_id": v}, "draft_created")
    return receipt(conn, key, response)


@router.get("/manuscripts")
def library(
    conn: DB,
    user: Actor,
    cursor: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    q: str = Query("", max_length=500),
    state: str | None = None,
) -> Data:
    require(user, "author", "editor")
    rows = (
        conn.execute(
            text(
                PAPER_FIELDS
                + """
        WHERE position(lower(:q) in lower(v.metadata->>'title'))>0
          AND m.state=coalesce(:state,m.state)
          AND v.number=(SELECT max(number) FROM versions WHERE paper=m.id)
        ORDER BY m.updated_at DESC,m.id LIMIT :limit OFFSET :cursor
    """
            ),
            {"q": q, "state": state, "limit": limit + 1, "cursor": cursor},
        )
        .mappings()
        .all()
    )
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_cursor": cursor + limit if len(rows) > limit else None,
    }


@router.get("/manuscripts/{key}")
def details(key: UUID, conn: DB, user: Actor, response: Response) -> Data:
    return receipt(conn, key, response)


@router.patch("/manuscripts/{key}")
def edit(
    key: UUID, body: Metadata, user: Actor, conn: DB, response: Response, revision: Revision = None
) -> Data:
    require(user, "author")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Draft")
    if not body.model_fields_set:
        raise HTTPException(422, "Supply at least one field.")
    merged = Metadata.model_validate({**item["metadata"], **body.model_dump(exclude_unset=True)})
    if item["number"] > 1 and sorted(a.email.lower() for a in merged.authors) != sorted(
        a["email"].lower() for a in item["metadata"]["authors"]
    ):
        raise HTTPException(409, "Author email changes require a new conflict and routing check.")
    conn.execute(
        text("UPDATE versions SET metadata=CAST(:data AS jsonb) WHERE id=:v"),
        {"data": validate(conn, merged), "v": item["version_id"]},
    )
    record(conn, item, "draft_saved")
    return receipt(conn, key, response)


@router.post("/manuscripts/{key}/upload", status_code=202)
def upload(
    key: UUID,
    version_id: Annotated[UUID, Form()],
    file: UploadFile,
    conn: DB,
    user: Actor,
    response: Response,
    revision: Revision = None,
) -> Data:
    require(user, "author")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Draft")
    if item["version_id"] != version_id:
        raise HTTPException(409, "Refresh the draft version.")
    if file.size and file.size > MAX_BYTES:
        raise HTTPException(413, "PDFs must be at most 20 MiB.")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "PDFs must be at most 20 MiB.")
    if (
        not (file.filename or "").lower().endswith(".pdf")
        or file.content_type != "application/pdf"
        or not data.startswith(b"%PDF-")
    ):
        raise HTTPException(415, "Choose a PDF with a .pdf extension.")
    job = queue(conn, item, data)
    response.headers["Location"] = f"/api/v1/ai/jobs/{job['id']}"
    return job


@router.post("/manuscripts/{key}/submit")
def submit(
    key: UUID, body: Version, user: Actor, conn: DB, response: Response, revision: Revision = None
) -> Data:
    require(user, "author")
    item = paper(conn, key, lock=True)
    if item["version_id"] != body.version_id or item["state"] == "Withdrawn":
        raise HTTPException(409, "This version cannot be submitted.")
    if item["submitted_at"]:
        return receipt(conn, key, response)
    expect(item, revision, "Draft")
    validate(conn, Metadata.model_validate(item["metadata"]), True)
    if not item["document_id"] or item["job"]["status"] in ("queued", "running"):
        raise HTTPException(409, "Wait for a validated PDF before submitting.")
    conn.execute(
        text("UPDATE versions SET submitted_at=now(),submitted_document=:doc WHERE id=:v"),
        {"v": body.version_id, "doc": item["document_id"]},
    )
    record(conn, item, "submitted", "Submitted")
    return receipt(conn, key, response)


@router.post("/manuscripts/{key}/withdraw")
def withdraw(
    key: UUID,
    body: Withdrawal,
    user: Actor,
    conn: DB,
    response: Response,
    revision: Revision = None,
) -> Data:
    require(user, "author")
    item = paper(conn, key, lock=True)
    check_revision(revision, item["revision"])
    if item["state"] in {"Accepted", "Rejected", "Archived"} or conn.scalar(
        text("SELECT decision_pending(:v)"), {"v": item["version_id"]}
    ):
        raise HTTPException(409, "Withdrawal is closed during or after a decision.")
    if item["state"] != "Withdrawn":
        conn.execute(
            text("""
            UPDATE pdf_jobs SET status='cancelled',pending=NULL,lease_until=NULL,finished_at=now()
            WHERE version_id=:v AND status IN ('queued','running')
        """),
            {"v": item["version_id"]},
        )
        record(conn, item, "withdrawn", "Withdrawn")
    return receipt(conn, key, response)


@router.get("/manuscripts/{key}/versions")
def versions(key: UUID, user: Actor, conn: DB) -> Data:
    paper(conn, key)
    rows = conn.execute(
        text("""
        SELECT v.id,v.number,v.metadata->>'title' AS title,v.submitted_at,
          (SELECT note FROM revision_requests WHERE version_id=v.id) AS request,
          (SELECT letter FROM revision_responses WHERE version_id=v.id) AS letter,
          (SELECT replies FROM revision_responses WHERE version_id=v.id) AS replies,
          EXISTS(SELECT FROM extractions WHERE version_id=v.id) AS extracted,
          (SELECT package FROM releases WHERE version_id=v.id) AS released,
          (SELECT jsonb_agg(jsonb_build_object('id',d.id,'sha256',d.sha256,'pages',d.pages,
           'number',d.upload_number,'created_at',d.created_at) ORDER BY d.upload_number DESC)
           FROM documents d WHERE d.version_id=v.id AND (acting_role()='author' OR
             d.upload_number=(SELECT max(upload_number) FROM documents WHERE version_id=v.id))) AS uploads
        FROM versions v WHERE v.paper=:id ORDER BY v.number DESC
    """),
        {"id": key},
    ).mappings()
    return {"items": [dict(row) for row in rows], "next_cursor": None}


@router.get("/manuscripts/{key}/timeline")
def timeline(key: UUID, user: Actor, conn: DB) -> Data:
    paper(conn, key)
    events = conn.execute(
        text("""
      SELECT e.id,e.kind,e.created_at,e.role,v.number FROM manuscript_events e
      JOIN versions v ON v.id=e.version_id WHERE v.paper=:id
      AND (acting_role()='author' OR e.id >= (SELECT min(id) FROM manuscript_events
        WHERE version_id=v.id AND kind='submitted')) ORDER BY e.id DESC
    """),
        {"id": key},
    ).mappings()
    return {"items": [dict(row) for row in events], "next_cursor": None}


@router.get("/versions/{version}/document")
def document(
    version: UUID,
    user: Actor,
    conn: DB,
    upload_number: int | None = Query(None, ge=1),
    requested: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    if upload_number is not None:
        require(user, "author")
    if user.role == "reviewer":
        row = conn.execute(
            text("SELECT * FROM reviewer_pdf(:v,:policy)"), {"v": version, "policy": policy()}
        ).first()
    else:
        row = conn.execute(
            text("""
           SELECT id,content FROM documents WHERE version_id=:v
           AND upload_number=coalesce(:n,upload_number) ORDER BY upload_number DESC LIMIT 1
        """),
            {"v": version, "n": upload_number},
        ).first()
    if not row:
        raise HTTPException(404, "Document not found.")
    data = row.content
    size = len(data)
    headers = {
        "Content-Disposition": 'inline; filename="manuscript.pdf"',
        "Accept-Ranges": "bytes",
        "Content-Security-Policy": "sandbox; default-src 'none'",
    }
    if requested:
        match = re.fullmatch(r"bytes=(\d{0,15})-(\d{0,15})", requested)
        if not match or not any(match.groups()):
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        a, b = match.groups()
        start = int(a) if a else max(size - int(b), 0)
        end = min(int(b), size - 1) if a and b else size - 1
        if start > end:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        data = data[start : end + 1]
    audit(conn, user.id, "document_read", detail=str(row.id))
    return Response(
        data, status_code=206 if requested else 200, media_type="application/pdf", headers=headers
    )


@router.get("/admin/routing")
def routing(conn: DB, admin: Admin) -> Data:
    items = conn.execute(text("SELECT * FROM routing_queue() ORDER BY received,id")).mappings()
    editors = conn.execute(
        text("""
      SELECT u.id,u.display_name FROM users u JOIN user_roles r ON u.id=r.account
      WHERE r.role='editor' AND u.status='active' AND u.id<>principal() ORDER BY u.display_name,u.id
    """)
    ).mappings()
    return {
        "items": [dict(row) for row in items],
        "editors": [dict(row) for row in editors],
        "next_cursor": None,
    }


@router.post("/admin/route")
def route(body: Route, conn: DB, admin: Admin, revision: Revision = None) -> Data:
    if not revision or not re.fullmatch(r'"\d{1,9}"', revision):
        raise HTTPException(428, "Include the routing revision.")
    updated = conn.scalar(
        text("SELECT assign_editor(:manuscript_id,:editor_id,:expected)"),
        {**body.model_dump(), "expected": int(revision[1:-1])},
    )
    if updated == -1:
        raise HTTPException(412, "Refresh the routing queue.")
    if not updated:
        raise HTTPException(
            409, "This assignment is unavailable. Check eligibility and processing status."
        )
    audit(conn, admin.id, "editor_assigned", body.editor_id, str(body.manuscript_id))
    return {**body.model_dump(), "revision": updated}


@router.post("/editor/screen")
def screen(
    body: Screen, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "editor")
    item = paper(conn, body.manuscript_id, lock=True)
    expect(item, revision, "Submitted")
    conn.execute(
        text("UPDATE manuscripts SET mode=:mode WHERE id=:manuscript_id"), body.model_dump()
    )
    record(conn, item, "screening_started", "Screening")
    return receipt(conn, body.manuscript_id, response)


@router.post("/ai/manuscripts/{key}/extract", status_code=202)
def extract(
    key: UUID, body: Extract, conn: DB, user: Actor, response: Response, revision: Revision = None
) -> Data:
    require(user, "editor")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Screening", "Failed")
    if item["version_id"] != body.version_id or item["document_id"] != body.document_id:
        raise HTTPException(409, "Use the current submitted PDF.")
    job = queue(conn, item)
    response.headers["Location"] = f"/api/v1/ai/jobs/{job['id']}"
    return job


@router.get("/ai/jobs/{key}")
def status(key: UUID, user: Actor, conn: DB) -> Data:
    row = (
        conn.execute(
            text(f"""
        SELECT {JOB_FIELDS} FROM pdf_jobs WHERE id=:id AND
         (acting_role()='author' OR kind='extract')
    """),
            {"id": key},
        )
        .mappings()
        .first()
    )
    if not row:
        index_job = semantic.lookup(conn, key=key)
        if index_job is not None:
            return index_job
        ranking = matching.lookup(conn, key=key)
        if ranking is not None:
            return ranking
        draft = (
            conn.execute(
                text("""SELECT id, 'review' AS kind,status,category,assignment_id,
            trace,created_at,finished_at,error_code FROM review_jobs WHERE id=:id"""),
                {"id": key},
            )
            .mappings()
            .first()
        )
        if draft:
            from app.ai.rag import source

            source(conn, draft.assignment_id)
            return dict(draft)
        raise HTTPException(404, "Job not found.")
    return dict(row)


@router.get("/ai/jobs/{key}/result")
def evidence(key: UUID, user: Actor, conn: DB) -> Data:
    job = status(key, user, conn)
    if job["status"] != "succeeded":
        raise HTTPException(409, "No successful result for this job.")
    if job["kind"] == "recommend":
        return matching.report(conn, job)
    if job["kind"] == "review":
        row = conn.execute(
            text("""SELECT s.id,s.original,s.disposition,s.edited_text,e.citation
              FROM review_suggestions s JOIN review_evidence e ON s.id=e.suggestion_id
              WHERE s.job_id=:id"""),
            {"id": key},
        ).one()
        return {
            "id": row.id,
            **row.original,
            "disposition": row.disposition,
            "edited_text": row.edited_text,
            "evidence": [row.citation],
        }
    if job["kind"] in ("analyze", "profile"):
        return job
    if job["kind"] == "validate":
        return dict(
            conn.execute(
                text("""
           SELECT d.id,d.pages,d.sha256 FROM documents d JOIN pdf_jobs j ON j.document_id=d.id
           WHERE j.id=:id
        """),
                {"id": key},
            )
            .mappings()
            .one()
        )
    result = dict(
        conn.execute(text("SELECT * FROM extractions WHERE job_id=:id"), {"id": key})
        .mappings()
        .one()
    )
    history = conn.execute(
        text("""
        SELECT id,role,field,replacement,reason,created_at FROM corrections
        WHERE version_id=:v ORDER BY created_at,id
    """),
        {"v": job["version_id"]},
    ).mappings()
    result["corrections"] = [dict(r) for r in history]
    result["effective_metadata"] = {
        **result["evidence"]["metadata"],
        **{r["field"]: r["replacement"] for r in result["corrections"] if r["role"] == "editor"},
    }
    return result


@router.post("/versions/{version}/corrections", status_code=201)
def correct(
    version: UUID, body: Correction, user: Actor, conn: DB, revision: Revision = None
) -> Data:
    key = conn.scalar(text("SELECT paper FROM versions WHERE id=:v"), {"v": version})
    if not key:
        raise HTTPException(404, "Version not found.")
    item = paper(conn, key, lock=True)
    expect(item, revision, "Extracted")
    if item["version_id"] != version or "\x00" in body.replacement + body.reason:
        raise HTTPException(422, "Check the version and correction.")
    change = conn.scalar(
        text("""
      INSERT INTO corrections(version_id,actor,role,field,replacement,reason)
      VALUES (:v,principal(),acting_role(),:field,:replacement,:reason) RETURNING id
    """),
        {"v": version, **body.model_dump()},
    )
    if user.role == "editor" and body.field != "byline":
        conn.execute(
            text("""
          UPDATE semantic_jobs SET status='obsolete',lease_until=NULL
          WHERE version_id=:v AND status<>'obsolete'
        """),
            {"v": version},
        )
    record(conn, item, "correction_proposed" if user.role == "author" else "correction_applied")
    return {"id": change}
