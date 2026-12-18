"""CPU encoder checks and PostgreSQL isolation. No external API or assessed dataset."""

import math

import pytest
from sqlalchemy import text
from test_identity import ROOT, account
from test_identity import mailbox as mailbox
from test_manuscripts import assign, check, create, fixture_pdf, granted, rev, upload

from app.ai.classification import analyze
from app.ai.embeddings import artifacts, encoder
from app.ai.preprocessing import normalize, split
from app.db import bind_actor, transaction
from app.workers import pdf, semantic

ME = ROOT + "/reviewers/me"


def test_cpu_and_anchoring():
    raw = "  Cafe\u0301   re-\nsearch  β  ≠  x²  is not data. "
    clean, positions = normalize(raw)
    assert clean == "Café research β ≠ x² is not data."
    start = clean.index("research")
    assert raw[positions[start][0] : positions[start + 7][1]] == "re-\nsearch"
    model = encoder()
    value = "machine learning classification " * 260
    passages, clipped = split([{"text": value, "page": 2, "name": "Methods"}], model, 1)
    assert clipped and len(passages) == 1 and len(passages[0].window.ids) == 256
    assert passages[0].location["quote"] == value[: passages[0].location["end_at"]]
    assert len(list(model.windows(value))) > 2
    with pytest.raises(ValueError):
        model.text("    ")
    report, rows = analyze(
        {
            "sections": [
                {
                    "text": "Neural machine translation and natural language processing with language models.",
                    "page": 1,
                    "name": "Abstract",
                },
                {"text": "citation title", "name": "References", "page": 2},
            ],
            "summary": "NLP and machine translation",
            "extraction_id": "fixture",
            "sha256": "synthetic",
        }
    )
    assert report["chunks"] == 1 and report["keywords"]
    assert "Natural Language Processing" in [d["domain"] for d in report["domains"]]
    for row in rows:
        assert len(row["embedding"]) == 384
        assert math.isclose(math.hypot(*row["embedding"]), 1, abs_tol=1e-6)
    assert all(row.get("section") != "References" for row in rows)


def test_reviewers(mailbox, monkeypatch):
    reviewer, me = granted(mailbox, "reviewer")
    editor, _ = granted(mailbox, "editor")
    other, _ = granted(mailbox, "reviewer")
    url = ROOT + "/reviewers/" + me["id"]
    assert reviewer.get(ME).json()["revision"] == 0
    assert reviewer.post(ME + "/index", headers=rev(reviewer, ME)).status_code == 422
    assert (
        reviewer.patch(ME, json={"keywords": ["NLP", "nlp"]}, headers=rev(reviewer, ME)).status_code
        == 422
    )
    domain = reviewer.get(ROOT + "/domains").json()["items"][0]["id"]
    before = rev(reviewer, ME)
    save = reviewer.patch(
        ME,
        json={
            "expertise": ["Information retrieval"],
            "interests": "Document ranking",
            "keywords": ["NLP"],
            "domain_ids": [domain],
        },
        headers=before,
    )
    assert save.status_code == 200, save.text
    assert reviewer.patch(ME, json={"interests": "stale"}, headers=before).status_code == 412
    publication = {
        "title": "Synthetic test for indexing",
        "source": "Synthetic fixture",
        "abstract": "Index retrieval",
        "doi": "https://doi.org/10.0000/SYNTHETIC",
    }
    work = reviewer.post(ME + "/publications", json=publication, headers=rev(reviewer, ME))
    assert work.status_code == 201, work.text
    assert (
        reviewer.post(
            ME + "/publications",
            json={**publication, "title": "other", "doi": "10.0000/synthetic"},
            headers=rev(reviewer, ME),
        ).status_code
        == 409
    )
    assert (
        reviewer.post(
            ME + "/publications",
            json={**publication, "doi": None, "title": " Synthetic TEST   for indexing "},
            headers=rev(reviewer, ME),
        ).status_code
        == 409
    )
    assert editor.get(url).status_code == 404
    for capacity in (-1, 0, 3):
        res = reviewer.patch(
            ME + "/availability",
            json={"available": True, "capacity": capacity},
            headers=rev(reviewer, ME),
        )
        assert res.status_code == (200 if capacity == 3 else 422), res.text
    assert other.get(url).status_code == 404
    assert editor.get(url).json()["publications"][0]["verification"] == "self_reported"
    listing = editor.get(ROOT + "/reviewers?q=Information")
    assert me["email"] not in listing.text and me["id"] in listing.text
    index = reviewer.post(ME + "/index", headers=rev(reviewer, ME))
    assert index.status_code == 202, index.text
    loc = index.headers["location"]
    assert semantic.run_once()
    report = reviewer.get(loc + "/result").json()
    assert report["report"] == {"profile": True, "publications": 1}, report
    assert editor.get(loc).status_code == 404
    assert reviewer.post(ME + "/index", headers=rev(reviewer, ME)).json()["reused"]
    with transaction() as conn:
        bind_actor(conn, me["id"], "reviewer")
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM representations WHERE job_id=:j AND vector_dims(embedding)=384"
                ),
                {"j": report["id"]},
            )
            == 2
        )
    with monkeypatch.context() as patch:
        patch.setattr(artifacts, "FINGERPRINT", "another-revision")
        assert reviewer.get(loc).status_code == 404
    removed = reviewer.delete(ME + "/publications/" + work.json()["id"], headers=rev(reviewer, ME))
    assert removed.status_code == 204, removed.text
    assert reviewer.get(loc).status_code == 404
    assert (
        reviewer.patch(
            ME + "/availability",
            json={"available": False, "capacity": 0},
            headers=rev(reviewer, ME),
        ).status_code
        == 200
    )
    assert editor.get(url).status_code == 404


def prepare(author, me, editor, handler, admin, mode="single_blind"):
    url, v = create(author, me)
    key = url.split("/")[-1]
    assert upload(author, url, v, fixture_pdf()).status_code == 202
    assert pdf.run_once()
    submitted = check(author, url + "/submit", {"version_id": v})
    assign(admin, key, handler)
    assert (
        editor.post(
            ROOT + "/editor/screen",
            json={"manuscript_id": key, "mode": mode},
            headers=rev(editor, url),
        ).status_code
        == 200
    )
    job = editor.post(
        ROOT + f"/ai/manuscripts/{key}/extract",
        headers=rev(editor, url),
        json={"version_id": v, "document_id": submitted["document_id"]},
    )
    assert pdf.run_once()
    extraction = editor.get(job.headers["location"] + "/result").json()
    return url, extraction


def test_isolated_retrieval_and_invalidation(mailbox, monkeypatch):
    author, me = account(mailbox)
    editor, handler = granted(mailbox, "editor")
    admin, _ = granted(mailbox, "admin")
    outsider, another = granted(mailbox, "editor")
    ids = set()
    for _ in range(2):
        url, extraction = prepare(author, me, editor, handler, admin)
        key = url.split("/")[-1]
        version = extraction["version_id"]
        endpoint = ROOT + f"/ai/manuscripts/{key}/analyze"
        path = ROOT + f"/versions/{version}"
        body = {"version_id": version, "extraction_id": extraction["id"]}
        queued = editor.post(endpoint, json=body, headers=rev(editor, url))
        assert queued.status_code == 202, queued.text
        assert semantic.run_once()
        loc = queued.headers["location"]
        status = editor.get(loc + "/result").json()
        assert status["status"] == "succeeded" and status["dimensions"] == 384, status
        assert status["id"] not in ids
        ids.add(status["id"])
        assert "embedding" not in status and "source_sha256" in status["report"]
        repeat = editor.post(endpoint, json=body, headers=rev(editor, url))
        assert repeat.json()["reused"] and repeat.json()["id"] == status["id"]
        q = {"q": "ruled table"}
        found = editor.post(path + "/evidence", json=q)
        assert found.status_code == 200, found.text
        rows = found.json()["items"]
        assert rows[0]["section"] == "Methodology"
        assert len(rows) == status["report"]["chunks"]
        for r in rows:
            original = extraction["evidence"]["sections"][r["part"]]["text"]
            assert r["quote"] == original[r["start_at"] : r["end_at"]]
            assert r["section"] != "References" and "embedding" not in r
        for denied in (author, admin, outsider):
            assert denied.get(loc).status_code == 404
            assert denied.post(path + "/evidence", json=q).status_code in (403, 404)
        with transaction() as conn:
            bind_actor(conn, another["id"], "editor")
            assert conn.scalar(text("SELECT count(*) FROM representations")) == 0
    with monkeypatch.context() as patch:
        patch.setattr(artifacts, "FINGERPRINT", "stale")
        assert editor.post(path + "/evidence", json=q).status_code == 409
    correction = {
        "field": "abstract",
        "replacement": "Updated test abstract",
        "reason": "Synthetic check",
    }
    for actor in [author, editor]:
        res = actor.post(path + "/corrections", json=correction, headers=rev(actor, url))
        assert res.status_code == 201, res.text
        assert editor.get(loc).status_code == (200 if actor is author else 404)
    assert editor.post(path + "/evidence", json=q).status_code == 409
    new = editor.post(endpoint, json=body, headers=rev(editor, url))
    assert new.json()["id"] not in ids
    assign(admin, key, another)
    assert not semantic.run_once()
    assert editor.get(new.headers["location"]).status_code == 404
    assert outsider.get(path + "/analysis").json()["job"] is None
    check(author, url + "/withdraw", {"confirm": True})
    assert outsider.post(path + "/evidence", json=q).status_code == 404
