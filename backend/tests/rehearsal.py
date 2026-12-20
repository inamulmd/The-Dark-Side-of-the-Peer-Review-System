"""Opt-in release rehearsal. Run alone against the temporary PostgreSQL service."""

import io
import json
import os
import subprocess
import sys
from itertools import count
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import create_engine, text
from test_identity import ORIGIN, ROOT, account
from test_identity import mailbox as mailbox
from test_manuscripts import assign, check, create, granted, rev, upload
from test_reviews import DRAFT, REVIEWS, SCORES, design_pdf
from test_screening import invitation, participant, rank

from app.config import settings
from app.integrations import providers
from app.main import app
from app.workers import pdf, review, semantic

PROJECT = Path(__file__).resolve().parents[2]


def revision_pdf():
    out = io.BytesIO()
    c = Canvas(out, pagesize=(600, 800))
    for i, line in enumerate(
        [
            "Synthetic design study",
            "Abstract: We examine held out performance.",
            "1. Methods",
            "We grouped the 200 samples by patient before splitting the data.",
            "We collected four samples from each patient.",
            "Each patient appears in only one split. We used a fixed random seed.",
        ]
    ):
        c.drawString(40, 710 - 25 * i, line)
    c.showPage()
    c.save()
    return out.getvalue()


def test_full_rehearsal(mailbox, monkeypatch):
    # Model independent clients, each with its own cookie jar and source address.
    addresses = count(1)
    monkeypatch.setattr(
        "test_identity.fresh",
        lambda: TestClient(
            app, headers={"Origin": ORIGIN}, client=(f"192.0.2.{next(addresses)}", 50000)
        ),
    )
    assert settings().url().database == "peerlens_test" and os.environ["PEERLENS_TEST"] == "1"
    assert providers.available(), "Install the pinned local model first"
    author, me = account(mailbox)
    editor, handler = granted(mailbox, "editor")
    admin, _ = granted(mailbox, "admin")
    _, held = participant(mailbox, "Test institution")
    url, v = create(author, me)
    key = url.split("/")[-1]
    base = ROOT + "/ai/manuscripts/" + key
    trace = {"paper": key, "rounds": []}

    def post(path, data, expected=200):
        res = editor.post(path, headers=rev(editor, url), json=data)
        assert res.status_code == expected, res.text[:300]
        return res.json()

    for number, document in enumerate([design_pdf(), revision_pdf()], 1):
        if number == 2:
            v = check(
                author,
                url + "/revisions",
                {
                    "text": "We now group samples before splitting.",
                    "replies": ["Each patient belongs to one split."],
                },
                201,
            )["version_id"]
            assert editor.get(url).status_code == 404
        assert upload(author, url, v, document).status_code == 202 and pdf.run_once()
        submitted = check(author, url + "/submit", {"version_id": v})
        if number == 1:
            assign(admin, key, handler)
        post(ROOT + "/editor/screen", dict(manuscript_id=key, mode="single_blind"))
        post(base + "/extract", dict(version_id=v, document_id=submitted["document_id"]), 202)
        assert pdf.run_once()
        job = editor.get(url).json()["job"]
        extraction = editor.get(ROOT + "/ai/jobs/" + job["id"] + "/result").json()
        assert extraction["version_id"] == v and extraction["evidence"]["sections"]
        board = ROOT + "/editor/versions/" + v
        if number == 2:
            comparison = editor.get(board + "/comparison").json()
            assert comparison["changes"] and comparison["semantic"]
        people = [participant(mailbox, f"Independent lab {number}-{i}") for i in (1, 2)]
        queued = editor.post(
            base + "/analyze",
            json=dict(version_id=v, extraction_id=extraction["id"]),
            headers=rev(editor, url),
        )
        assert queued.status_code == 202 and semantic.run_once()
        idx = editor.get(queued.headers["location"] + "/result").json()
        assert idx["dimensions"] == 384 and idx["report"]["keywords"]
        conflicts = editor.post(base + "/check-conflicts", json={"version_id": v}).json()
        hold = next(c for c in conflicts["items"] if c["id"] == held)
        assert hold["state"] == "hold" and hold["findings"]
        entry = dict(
            version=v, index=idx["id"], hold=hold["findings"][0]["rule"], ranks=[], reviews=[]
        )
        trace["rounds"].append(entry)
        for i, (client, rid) in enumerate(people):
            run = rank(editor, url, v, base)
            candidates = editor.get(ROOT + "/ai/jobs/" + run + "/result").json()["candidates"]
            row = next(c for c in candidates if c["id"] == rid)
            assert row["scores"]["D"] == pytest.approx(
                sum(x or 0 for x in row["features"]["contributions"].values())
            )
            entry["ranks"].append(run)
            ticket = post(ROOT + "/editor/assign-reviewer", invitation(v, rid, run), 201)["id"]
            invite = ROOT + "/invitations/" + ticket + "/respond"
            assert (
                client.post(
                    invite, json=dict(action="accept", conflict_attestation=True)
                ).status_code
                == 200
            )
            doc = ROOT + "/versions/" + v + "/document"
            assert client.get(doc).content == document
            path = REVIEWS + "/" + client.post(REVIEWS, json={"assignment_id": ticket}).json()["id"]
            if number == 1 and i == 0:
                q = client.post(
                    base + "/generate-review",
                    json={"assignment_id": ticket, "categories": ["design"]},
                )
                assert q.status_code == 202 and review.run_once()
                location = q.headers["location"]
                assert client.get(location).json()["status"] == "succeeded"
                suggestion = client.get(location + "/result").json()
                assert (
                    suggestion["verification"] == "quote_checked"
                    and "patient" in suggestion["evidence"][0]["quote"]
                )
                entry["suggestion"] = suggestion["id"]
                assert (
                    client.patch(
                        ROOT + "/suggestions/" + suggestion["id"],
                        headers=rev(client, path),
                        json=dict(
                            disposition="edit", edited_text="Separate patients across splits."
                        ),
                    ).status_code
                    == 200
                )
            score = (1 if i == 0 else 5) if number == 1 else 4
            body = {**DRAFT, "scores": {**SCORES, "methodology": score}}
            if number == 2:
                body.update(
                    summary="Patient grouping is clear.",
                    comments=[{"body": "The revision addresses the split."}],
                    recommendation="accept",
                )
            assert client.patch(path, headers=rev(client, path), json=body).status_code == 200
            result = check(client, path + "/submit", {"attest": True})
            if number == 1 and i == 0:
                assert result["incorporated"] == ["Separate patients across splits."]
            assert client.get(doc).status_code == 404
            entry["reviews"].append(path.split("/")[-1])
        report = editor.get(board + "/disagreement").json()
        assert report["count"] == 2
        if number == 1:
            assert report["attention"]
        path = url + "/decision"
        ctx = editor.get(path).json()
        outcome = "Major revision" if number == 1 else "Accepted"
        decision = post(
            path,
            dict(
                panel=ctx["panel"],
                selected=[ctx["choices"][1]["key"]],
                outcome=outcome,
                rationale="Separate patients across splits."
                if number == 1
                else "Both reviewers verified the revision.",
            ),
            201,
        )
        entry["decision"] = decision["id"]
        assert author.get(path).status_code == 403
        assert all(
            not r["released"] for r in author.get(url + "/versions").json()["items"] if r["id"] == v
        )
        post(path + "/release", dict(decision_id=decision["id"], confirm=True))
        received = next(r for r in author.get(url + "/versions").json()["items"] if r["id"] == v)
        assert received["released"]["outcome"] == outcome and DRAFT["private_note"] not in str(
            received
        )
    stats = editor.get(ROOT + "/editor/analytics?state=Accepted").json()
    assert stats["total"] == 1 and stats["items"][0]["id"] == key
    owner = create_engine(settings().url(migration=True))
    with owner.connect() as conn:
        trace["audit"] = [
            dict(r)
            for r in conn.execute(
                text("SELECT id,action FROM audit WHERE detail=:k"), {"k": key}
            ).mappings()
        ]
    owner.dispose()
    assert sum(r["action"] == "decision_released" for r in trace["audit"]) == 2
    runs = []
    for _ in range(2):
        result = subprocess.check_output(
            [sys.executable, str(PROJECT / "research/experiments/phase11/run.py"), "check"],
            text=True,
        )
        runs.append(Path(result.strip().splitlines()[-1]).parent)
    subprocess.run(
        [
            sys.executable,
            str(PROJECT / "research/experiments/phase11/run.py"),
            "verify",
            *map(str, runs),
        ],
        check=True,
    )
    trace["replay"] = [p.name for p in runs]
    target = PROJECT / ".local/rehearsal.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(trace, indent=2, default=str), encoding="utf8")
