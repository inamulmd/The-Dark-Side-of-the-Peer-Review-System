"""Rebuild an English text PDF from reviewed text, never copy original PDF objects."""

import base64
import hashlib
import io
import json
import re
import textwrap
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import Field, StrictBool
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]
from sqlalchemy import text

from app.ai.rag import Data
from app.analysis import extracted
from app.db import audit
from app.manuscripts import Revision, expect, require
from app.schemas import Body
from app.security import DB, Actor
from app.services.manuscripts import paper

router = APIRouter(tags=["Reviewer copies"])
CONTACT = re.compile(
    r"(?<![\w.+-])[\w.+-]+@[\w.-]+|(?:https?://|www\.)\S+|\b\d{4}-\d{4}-\d{4}-[\dX]{4}\b",
    re.I,
)
CUES = re.compile(
    r"\b(?:our previous|our earlier|at our|university|college|institute|department|laboratory|funded|grant|acknowledg\w*|corresponding author|affiliation|orcid|copyright)\b",
    re.I,
)


class Copy(Body):
    body: str = Field(min_length=10, max_length=300000)
    summary: str = Field(min_length=8, max_length=1500)
    digest: str | None = None
    checked: StrictBool = False


def redact(value: str, authors: list[Data]) -> str:
    value = CONTACT.sub("[contact removed]", value)
    for a in authors:
        terms = [a["name"], a["affiliation"], *a["name"].split()]
        for token in terms:
            if len(token.strip()) >= 3:
                value = re.sub(
                    r"(?<!\w)" + re.escape(token.strip()) + r"(?!\w)",
                    "[removed]",
                    value,
                    flags=re.I,
                )
    return value


def render(value: str) -> tuple[bytes, list[Data]]:
    buf = io.BytesIO()
    pdf = Canvas(buf, pagesize=(612, 792), invariant=1)
    pdf.setTitle("Reviewer copy")
    pdf.setAuthor("")
    pdf.setCreator("PeerLens")
    lines = []
    for line in value.splitlines():
        lines.extend(textwrap.wrap(line, width=86) or [""])
    if len(lines) > 5000:
        raise HTTPException(422, "Shorten the copy to 100 pages or fewer.")
    sections = []
    for i in range(0, len(lines), 50):
        part = lines[i : i + 50]
        pdf.setFont("Courier", 10)
        for n, line in enumerate(part):
            pdf.drawString(46, 740 - n * 14, line)
        pdf.showPage()
        sections.append(
            dict(name="Reviewer copy", page=i // 50 + 1, text="\n".join(part), boxes=[])
        )
    pdf.save()
    return buf.getvalue(), sections


@router.get("/editor/versions/{version}/blind-copy")
def prepare(version: UUID, conn: DB, user: Actor) -> Data:
    require(user, "editor")
    v = extracted(conn, version)
    item = paper(conn, v["paper"])
    if (
        item["version_id"] != version
        or item["mode"] != "double_blind"
        or item["state"] != "Extracted"
    ):
        raise HTTPException(409, "Select a double-blind extracted version.")
    parts = v["sections"]
    raw = "\n\n".join(
        s["name"] + "\n" + s["text"]
        for s in parts
        if s["name"] not in {"Front matter", "Acknowledgements"}
    )
    authors = item["metadata"]["authors"]
    clean = redact(raw, authors)
    return dict(
        body=clean,
        summary=redact(item["metadata"]["abstract"], authors)[:1500],
        flagged=sorted(
            {
                s["page"]
                for s in parts
                if s["name"] in {"Front matter", "Acknowledgements", "References"}
                or CUES.search(s["text"])
                or redact(s["text"], authors) != s["text"]
            }
        ),
    )


@router.post("/editor/versions/{version}/blind-copy")
def preview(version: UUID, body: Copy, conn: DB, user: Actor, revision: Revision = None) -> Data:
    require(user, "editor")
    v = extracted(conn, version)
    item = paper(conn, v["paper"], lock=body.checked)
    expect(item, revision, "Extracted")
    if item["version_id"] != version or item["mode"] != "double_blind" or item["blind_ready"]:
        raise HTTPException(409, "The review copy is unavailable or already approved.")
    value = body.body.strip()
    combined = value + "\n" + body.summary
    if (
        len(value) < 10
        or len(body.summary.strip()) < 8
        or "\0" in combined
        or redact(combined, item["metadata"]["authors"]) != combined
    ):
        raise HTTPException(
            422,
            "Remove remaining author, institution, link or contact details and check the summary.",
        )
    try:
        value.encode("cp1252")
    except UnicodeEncodeError:
        raise HTTPException(
            422, "Replace unsupported symbols with plain text before previewing."
        ) from None
    content, sections = render(value)
    sha = hashlib.sha256(content).hexdigest()
    token = hashlib.sha256(content + body.summary.encode()).hexdigest()
    warnings = list(dict.fromkeys(m[0] for m in CUES.finditer(combined)))
    if not body.checked:
        return dict(pdf=base64.b64encode(content).decode(), digest=token, warnings=warnings)
    if token != body.digest:
        raise HTTPException(409, "Preview this exact copy and invitation summary before approving.")
    conn.execute(
        text("""INSERT INTO blind_copies(version_id,editor,content,sections,summary,sha256)
        VALUES(:v,principal(),:pdf,CAST(:s AS jsonb),:summary,:sha)"""),
        dict(v=version, pdf=content, s=json.dumps(sections), summary=body.summary, sha=sha),
    )
    audit(conn, user.id, "blind_copy_approved", detail=str(version))
    return {"approved": True}
