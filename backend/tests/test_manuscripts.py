"""Synthetic files only. Exercise real session/CSRF, PostgreSQL RLS, and offline Docker."""

import io
import subprocess
from uuid import UUID

import pytest
from PIL import Image
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import create_engine, event, text
from test_identity import ROOT, account, fresh
from test_identity import mailbox as mailbox

from app.ai.document_processing.extract import run
from app.config import settings
from app.db import bind_actor, transaction
from app.services.manuscripts import paper
from app.workers import pdf

LIB = ROOT + "/manuscripts"


def fixture_pdf(kind="normal", pages=1):
    out = io.BytesIO()
    c = Canvas(
        out, pagesize=(600, 800), encrypt=StandardEncryption("test") if kind == "locked" else None
    )
    for n in range(pages):
        if kind == "scan":
            c.drawInlineImage(Image.new("RGB", (90, 100), "gray"), 50, 80)
        elif kind == "columns":
            for row in range(5):
                c.drawString(40, 680 - row * 20, f"Column A line {row}")
                c.drawString(340, 680 - row * 20, f"Column B line {row}")
        elif n:
            c.drawString(40, 782, f"Test header {n + 1}")
            c.drawString(40, 710, "[2] Reference continued on the next page.")
            c.drawString(40, 15, str(n + 1))
        else:
            c.drawString(40, 782, f"Test header {n + 1}")
            c.drawString(40, 710, "Synthetic extraction fixture")
            c.drawString(40, 680, "Abstract: Verifying page order and source coordinates.")
            c.drawString(40, 650, "Keywords: tests, layout")
            c.drawString(40, 620, "1. Methods")
            c.drawString(40, 600, "The fixture uses a ruled table.")
            c.drawString(40, 570, "Table 1. Cells")
            c.grid([40, 120, 200], [480, 510, 540])
            c.drawString(50, 522, "Alpha")
            c.drawString(140, 522, "Beta")
            c.drawString(40, 450, "References")
            c.drawString(40, 430, "[1] Synthetic reference placeholder.")
            c.drawString(40, 15, str(n + 1))
        c.showPage()
    c.save()
    return out.getvalue()


def test_multiline_title_and_proposed_sections():
    out = io.BytesIO()
    c = Canvas(out, pagesize=(600, 800))
    c.setFont("Helvetica", 8)
    c.drawCentredString(300, 750, "Workshop draft")
    c.setFont("Helvetica-Bold", 18)
    for i, line in enumerate(["Evaluating", "Scientific Search", "Systems"]):
        c.drawCentredString(300, 710 - 23 * i, line)
    c.setFont("Helvetica", 10)
    c.drawCentredString(300, 630, "Example Author")
    for i, line in enumerate(
        [
            "1. Introduction",
            "Why retrieval matters.",
            "2. Proposed framework",
            "A search module ranks passages.",
            "3. Proposed evaluation",
            "We plan to measure latency.",
            "4. Conclusion",
            "A pilot remains necessary.",
        ]
    ):
        c.drawString(40, 580 - 22 * i, line)
    c.showPage()
    c.save()
    result = run(out.getvalue(), "extract")
    assert result["metadata"]["title"] == "Evaluating Scientific Search Systems"
    assert result["metadata"]["byline"] == "Example Author"
    parts = {p["name"]: p["text"] for p in result["sections"]}
    assert parts["Front matter"].startswith("Workshop draft")
    assert parts["Introduction"] == "Why retrieval matters."
    assert parts["Proposed framework"] == "A search module ranks passages."
    assert parts["Proposed evaluation"] == "We plan to measure latency."


def test_parser():
    single = run(fixture_pdf(), "extract")
    assert single["metadata"]["title"] == "Synthetic extraction fixture"
    assert "byline" not in single["metadata"]
    assert "Test header" in single["sections"][0]["text"]
    data = run(fixture_pdf(pages=2), "extract")
    assert data["metadata"]["title"] == "Synthetic extraction fixture"
    assert "Verifying" in data["metadata"]["abstract"]
    assert data["pages"][0]["tables"][0]["cells"][0] == ["Alpha", "Beta"]
    assert data["pages"][0]["captions"][0]["text"] == "Table 1. Cells"
    assert data["sections"][-1]["text"] == "[2] Reference continued on the next page."
    assert "Test header" not in str(data)
    assert all(section["boxes"] for section in data["sections"])
    assert [s["page"] for s in data["sections"] if s["name"] == "References"] == [1, 2]
    assert "Methodology" in [s["name"] for s in data["sections"]]
    columns = run(fixture_pdf("columns"), "extract")
    assert columns["pages"][0]["columns"] == 2 and "two columns" in columns["flags"][0]
    body = columns["sections"][0]["text"]
    assert body.index("A line 4") < body.index("B line 0")
    assert run(fixture_pdf("scan"), "extract") == {"error": "no_text"}
    assert run(fixture_pdf("locked"), "validate") == {"error": "encrypted_pdf"}
    assert run(fixture_pdf(pages=50), "validate") == {"page_count": 50}
    assert run(fixture_pdf(pages=51), "validate") == {"error": "page_limit"}
    assert run(b"%PDF-1.7\ninvalid\n%%EOF", "validate") == {"error": "invalid_pdf"}


def granted(mailbox, role):
    client, me = account(mailbox)
    owner = create_engine(settings().url(migration=True))
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO user_roles(account,role) VALUES (:id,:role)"),
            {"id": me["id"], "role": role},
        )
    owner.dispose()
    switch = client.post(ROOT + "/auth/role", json={"role": role})
    assert switch.status_code == 200, switch.text
    client.headers["x-csrf-token"] = switch.json()["csrf"]
    return client, me


def create(client, me, extra=None):
    domain = client.get(ROOT + "/domains").json()["items"][0]["id"]
    data = {
        "title": "Private synthetic fixture",
        "authors": [
            {"name": me["display_name"], "email": me["email"], "affiliation": "Test institution"}
        ],
        "abstract": "A synthetic document.",
        "keywords": ["test"],
        "domain_ids": [domain],
    }
    if extra:
        data["authors"].append({"name": "Other", "affiliation": "Test", "email": extra})
    res = client.post(LIB, json=data)
    assert res.status_code == 201, res.text
    item = res.json()
    return LIB + "/" + item["id"], item["version_id"]


def rev(client, url):
    return {"If-Match": client.get(url).headers["etag"]}


def upload(client, url, v, data):
    return client.post(
        url + "/upload",
        headers=rev(client, url),
        data={"version_id": v},
        files={"file": ("a-private-title.pdf", data, "application/pdf")},
    )


def check(client, url, data, status=200):
    res = client.post(url, json=data, headers=rev(client, url.rsplit("/", 1)[0]))
    assert res.status_code == status, res.text
    return res.json()


def assign(admin, key, editor, status=200):
    queue = admin.get(ROOT + "/admin/routing")
    assert "Private synthetic" not in queue.text
    row = next(i for i in queue.json()["items"] if i["id"] == key)
    res = admin.post(
        ROOT + "/admin/route",
        headers={"If-Match": f'"{row["revision"]}"'},
        json={"manuscript_id": key, "editor_id": editor["id"]},
    )
    assert res.status_code == status, res.text


@pytest.mark.parametrize("scan", [False, True])
def test_lifecycle(mailbox, scan):
    author, me = account(mailbox)
    peer, _ = account(mailbox)
    admin, _ = granted(mailbox, "admin")
    editor, handler = granted(mailbox, "editor")
    other, coauthor = granted(mailbox, "editor")
    url, v = create(author, me, coauthor["email"])
    key = url.split("/")[-1]
    download = ROOT + f"/versions/{v}/document"
    version = {"version_id": v}
    assert author.get(LIB).json()["items"][0]["id"] == key
    check(author, url + "/submit", version, 409)
    source = fixture_pdf("scan" if scan else "normal")
    upload_job = upload(author, url, v, source)
    assert upload_job.status_code == 202, upload_job.text
    assert author.get(download).status_code == 404
    assert upload(author, url, v, source).status_code == 409
    assert pdf.run_once()
    assert author.get(upload_job.headers["location"]).json()["status"] == "succeeded"
    if not scan:
        original = source
        source = fixture_pdf(pages=2)
        assert upload(author, url, v, source).status_code == 202
        assert pdf.run_once()
        assert author.get(download + "?upload_number=1").content == original
        assert len(author.get(url + "/versions").json()["items"][0]["uploads"]) == 2
    verified = author.get(url).json()
    assert verified["sha256"] == pdf.sha256(source).hexdigest()
    assert author.get(download).content == source
    assert author.get(download, headers={"Range": "bytes=0-4"}).content == b"%PDF-"
    assert author.get(download, headers={"Range": "bytes=-5"}).content == source[-5:]
    assert author.get(download, headers={"Range": "bytes=5-1"}).status_code == 416
    if not scan:
        bad = upload(author, url, v, b"%PDF-invalid")
        assert pdf.run_once()
        assert author.get(bad.headers["location"]).json()["error_code"] == "invalid_pdf"
        assert author.get(download).content == source
    headers = rev(author, url)
    first = author.post(url + "/submit", json=version, headers=headers)
    assert first.status_code == 200, first.text
    assert author.post(url + "/submit", json=version, headers=headers).json() == first.json()
    events = author.get(url + "/timeline").json()["items"]
    assert len([e for e in events if e["kind"] == "submitted"]) == 1
    assert author.patch(url, json={"title": "illegal"}, headers=rev(author, url)).status_code == 409
    assert upload(author, url, v, source).status_code == 409
    for denied in (peer, admin, editor, other):
        for path in (
            download,
            url,
            url + "/versions",
            url + "/timeline",
            upload_job.headers["location"],
        ):
            assert denied.get(path).status_code == 404
    assert fresh().get(download).status_code == 401
    with transaction() as conn:
        bind_actor(conn, coauthor["id"], "editor")
        assert not conn.scalar(text("SELECT 1 FROM documents WHERE version_id=:v"), {"v": v})
    assign(admin, key, coauthor, 409)
    assign(admin, key, handler)
    assert editor.get(download).content == source
    uploads = editor.get(url + "/versions").json()["items"][0]["uploads"]
    assert len(uploads) == 1 and uploads[0]["pages"] == (1 if scan else 2)
    assert editor.get(download + "?upload_number=1").status_code == 403
    with transaction() as conn:
        bind_actor(conn, handler["id"], "editor")
        assert (
            conn.scalar(text("SELECT count(*) FROM documents WHERE version_id=:v"), {"v": v}) == 1
        )
    screened = editor.post(
        ROOT + "/editor/screen",
        json={"manuscript_id": key, "mode": "double_blind"},
        headers=rev(editor, url),
    )
    assert screened.status_code == 200, screened.text
    for _ in range(2 if scan else 1):
        job = editor.post(
            ROOT + f"/ai/manuscripts/{key}/extract",
            headers=rev(editor, url),
            json={**version, "document_id": verified["document_id"]},
        )
        assert job.status_code == 202, job.text
        assert pdf.run_once()
        location = job.headers["location"]
        assert peer.get(location).status_code == 404
        if scan:
            assert editor.get(location).json()["error_code"] == "no_text"
            assert editor.get(url).json()["state"] == "Failed"
            assert editor.get(location + "/result").status_code == 409
            assert author.get(download).content == source
        else:
            result = location + "/result"
            correction = {"field": "title", "reason": "Test correction", "replacement": "Corrected"}
            for client in (author, editor):
                res = client.post(
                    ROOT + f"/versions/{v}/corrections", json=correction, headers=rev(client, url)
                )
                assert res.status_code == 201, res.text
                output = author.get(result).json()
                assert output["sha256"] == verified["sha256"]
                assert output["evidence"]["metadata"]["title"] != "Corrected"
                assert (output["effective_metadata"]["title"] == "Corrected") == (client == editor)
            assert len(output["corrections"]) == 2
    check(author, url + "/withdraw", {"confirm": True})
    assert editor.get(download).status_code == 404
    assert editor.get(location + "/result").status_code == 404
    assert author.get(url).json()["state"] == "Withdrawn"


def test_reclaim_interrupted_validation(mailbox):
    author, me = account(mailbox)
    url, version = create(author, me)
    source = fixture_pdf("columns")
    response = upload(author, url, version, source)
    assert response.status_code == 202
    job = response.json()["id"]
    with transaction() as conn:
        pdf.worker(conn)
        conn.execute(
            text("""
          UPDATE pdf_jobs SET status='running',attempts=1,lease_until=now()-interval '1 second'
          WHERE id=:job
        """),
            {"job": job},
        )
    assert pdf.run_once()
    receipt = author.get(response.headers["location"]).json()
    assert receipt["attempts"] == 2 and receipt["status"] == "succeeded"
    assert author.get(url).json()["sha256"] == pdf.sha256(source).hexdigest()
    assert not pdf.run_once()


def test_upload_guards_and_recovery(mailbox, monkeypatch):
    author, me = account(mailbox)
    url, v = create(author, me)
    assert upload(author, url, v, b"fake").status_code == 415
    assert upload(author, url, v, b"%PDF-" + b"x" * (20 * 1024 * 1024)).status_code == 413
    previous = rev(author, url)
    assert author.patch(url, json={"abstract": ""}, headers=previous).status_code == 200
    assert author.patch(url, json={"title": "Stale"}, headers=previous).status_code == 412
    check(author, url + "/submit", {"version_id": v}, 422)
    assert upload(author, url, v, fixture_pdf()).status_code == 202

    def timed_out(*args, **kwargs):
        raise subprocess.TimeoutExpired("docker", 60)

    monkeypatch.setattr(subprocess, "run", timed_out)
    for _ in range(3):
        with transaction() as conn:
            pdf.worker(conn)
            conn.execute(text("UPDATE pdf_jobs SET lease_until=NULL WHERE version_id=:v"), {"v": v})
        assert pdf.run_once()
    job = author.get(url).json()["job"]
    assert job["attempts"] == 3 and job["error_code"] == "timeout" and job["status"] == "failed"
    assert upload(author, url, v, fixture_pdf()).status_code == 202
    check(author, url + "/withdraw", {"confirm": True})
    assert not pdf.run_once()
    with transaction() as conn:
        bind_actor(conn, me["id"], "author")
        assert (
            conn.scalar(text("SELECT count(pending) FROM pdf_jobs WHERE version_id=:v"), {"v": v})
            == 0
        )


def test_pdf_status_consistent_during_worker_commit(mailbox):
    author, me = account(mailbox)
    url, version = create(author, me)
    assert upload(author, url, version, fixture_pdf()).status_code == 202
    with transaction() as conn:
        bind_actor(conn, me["id"], "author")

        # Commit in a different connection immediately after the manuscript SELECT.
        # A second job query under READ COMMITTED would now see a different state.
        @event.listens_for(conn, "after_cursor_execute", once=True)
        def finish(*_):
            assert pdf.run_once()

        item = paper(conn, UUID(url.split("/")[-1]))
        assert item["document_id"] is None
        assert item["job"]["status"] == "queued"
    current = author.get(url).json()
    assert current["document_id"] and current["job"]["status"] == "succeeded"
