"""Synthetic fixtures for the two review paths and the independent editorial checks."""

import json

import pytest
from test_identity import ROOT
from test_identity import mailbox as mailbox
from test_manuscripts import check, granted, rev, upload
from test_reviews import DRAFT, REVIEWS, SCORES, accepted, design_pdf
from test_screening import invitation, participant, rank

from app.ai import agents, disagreement, reporting, revisions
from app.ai.embeddings import artifacts
from app.integrations import providers
from app.workers import pdf, review


def test_graph_abstains(monkeypatch):
    trace = {}
    assert agents.run("design", [], {}, trace, lambda: None)[1] == "insufficient_evidence"
    assert trace["tokens"] == 0
    quote = "Observations were grouped by patient."
    info = dict(paper="paper", version_id="v", document_id="d", sha256="sha")
    data = {**info, "sections": [dict(page=1, name="Methodology", text=quote, boxes=[])]}
    row = dict(
        **info,
        keyword=1,
        quote=quote,
        chunk_id="one",
        section="Methodology",
        page=1,
        boxes=[],
        encoder=artifacts.FINGERPRINT,
        text_hash=artifacts.digest(quote),
        start_at=0,
        end_at=len(quote),
        part=0,
    )
    for answer in [
        '{"verdict":"uncertain"}',
        '{"verdict":"contradicted"}',
        "{}",
        '{"verdict":"supported","extra":1}',
    ]:

        def generate(category, focus, passages, verdict=answer):
            text = (
                verdict
                if category == "_verify"
                else json.dumps(
                    dict(
                        source="A",
                        title="Study design",
                        description=quote,
                        severity="minor",
                        improvement="Explain the grouping procedure.",
                    )
                )
            )
            return dict(text=text, used=1, ms=1, tokens=5)

        monkeypatch.setattr(providers, "generate", generate)
        _, error = agents.run("design", [row], data, trace, lambda: None)
        assert error == "withheld" and trace["tokens"] == 10
        assert quote not in str(trace)


def test_analysis_math():
    assert disagreement.contrasts("The design is clear.", "The design is not clear.") == [
        ["design is clear", "design is not clear"]
    ]
    assert not disagreement.contrasts("The design is clear.", "The writing is unclear.")
    row = [1, 2, 2, 3, 4, 4, 5]
    assert disagreement.concordance([row]) is None
    assert disagreement.concordance([row, [4] * 7]) is None
    assert disagreement.concordance([row, row]) == 1
    assert disagreement.concordance([row, [6 - x for x in row]]) == 0
    body = [
        dict(
            name="Methods",
            page=3,
            text="We used Python 3.12. The random seed was 42. We will measure accuracy. Code is not available.",
        ),
        dict(name="References", page=4, text="Hardware NVIDIA RTX 3080."),
    ]
    result = reporting.assessment(body, "machine_learning", {})
    rows = {i["key"]: i for i in result["items"]}
    assert rows["dependencies"]["status"] == "Present"
    assert rows["random_seeds"]["evidence"]["page"] == 3
    assert rows["evaluation_metrics"]["status"] == "Insufficient Evidence"
    assert rows["hardware"]["evidence"] is None
    assert rows["code_availability"]["status"] == "Missing"
    assert reporting.assessment(body, "conceptual", {})["applicable"] == 1
    assert (
        reporting.assessment(body, "conceptual", {"limitations": {"status": "Not Applicable"}})[
            "percent"
        ]
        is None
    )
    assert revisions.compare(body, body, [], "")["changes"] == []
    changed = revisions.compare(body, body[:1], [], "")
    assert changed["changes"][0]["after"] is None


def test_late_changes_are_visible(monkeypatch):
    monkeypatch.setattr(revisions, "SEMANTIC_LIMIT", 2)
    old = [dict(name="Methods", page=1, text="First line. Next line. Final line.")]
    new = [*old, dict(name="Conclusion", page=5, text="Further results.")]
    diff = revisions.compare(
        old, new, [{"text": "Explain further results."}], "Added further results."
    )
    assert diff["sampled"] and not diff["clipped"]
    assert diff["changes"][0]["after"]["page"] == 5
    assert diff["concerns"][0]["suggested"] == revisions.MANUAL


@pytest.mark.skipif(not providers.available(), reason="Optional local Qwen")
def test_team(mailbox, monkeypatch):
    monkeypatch.setattr("test_semantic.fixture_pdf", design_pdf)
    r, _, _, editor, _, base, a, path = accepted(mailbox)
    q = r.post(
        base + "/generate-review",
        json={"assignment_id": a, "categories": ["design"], "workflow": "team"},
    )
    assert q.status_code == 202, q.text
    assert review.run_once()
    result = r.get(q.headers["location"]).json()
    trace = result["trace"]
    print("Team", result["status"], trace.get("steps"), trace.get("tokens"))
    assert len(trace["steps"]) == 3 and trace["tokens"] <= 3980 and trace["api_cost_usd"] == 0
    verdict = trace["steps"][-1]["verdict"]
    assert (result["status"] == "succeeded") == (verdict == "supported")
    assert editor.get(path).status_code == 404
    draft = r.get(path).json()
    assert not draft["submitted_at"] and draft["summary"] == ""
    if verdict == "supported":
        assert draft["suggestions"][0]["disposition"] == "pending"
    else:
        assert not draft["suggestions"] and result["error_code"] == "withheld"


def test_two_reviews_and_revision(mailbox):
    second, rid = participant(mailbox, "Third lab")
    r, _, author, editor, v, base, _, path = accepted(mailbox)
    url = base.replace("/ai/", "/")
    root = ROOT + "/editor/versions/"
    board = root + v
    other, _ = granted(mailbox, "editor")
    for client in [author, other, r]:
        for suffix in ["/reporting", "/disagreement", "/comparison"]:
            assert client.get(board + suffix).status_code in (403, 404)
    assert editor.get(board + "/disagreement").json()["count"] == 0
    check(editor, url + "/request-revision", {"text": "Explain the sample."}, 409)
    invite = editor.post(
        ROOT + "/editor/assign-reviewer",
        headers=rev(editor, url),
        json=invitation(v, rid, rank(editor, url, v, base)),
    )
    assert invite.status_code == 201, invite.text
    ticket = invite.json()["id"]
    assert (
        second.post(
            ROOT + "/invitations/" + ticket + "/respond",
            json={"action": "accept", "conflict_attestation": True},
        ).status_code
        == 200
    )
    path2 = REVIEWS + "/" + second.post(REVIEWS, json={"assignment_id": ticket}).json()["id"]
    for client, link, score in [(r, path, 1), (second, path2, 5)]:
        body = {**DRAFT, "scores": {**SCORES, "methodology": score}}
        assert client.patch(link, json=body, headers=rev(client, link)).status_code == 200
        check(client, link + "/submit", {"attest": True})
    result = editor.get(board + "/disagreement")
    assert result.status_code == 200, result.text
    assert "For the editor only" not in result.text
    report = result.json()
    assert report["count"] == 2 and report["attention"]
    assert report["pairs"][0]["gaps"] == ["methodology"]
    assert report["pairs"][0]["similarity"] > 0.99

    def judge(version, kind, key, status):
        res = editor.post(
            root + version + "/judgments",
            headers=rev(editor, url),
            json={"kind": kind, "item": key, "status": status, "reason": "Checked the PDF."},
        )
        assert res.status_code == 201, res.text

    judge(v, "disagreement", report["key"], "Seek another review")
    judge(v, "reporting", "hardware", "Not Applicable")
    assert editor.get(board + "/reporting").json()["applicable"] == 15
    assert (
        second.post(
            path2 + "/declare-conflict",
            json={"reason": "Prior relationship"},
            headers=rev(second, path2),
        ).status_code
        == 201
    )
    stale = editor.get(board + "/disagreement").json()
    assert stale["count"] == 1 and stale["decision"] is None
    pending = check(editor, url + "/request-revision", {"text": "Explain the sample."})
    assert "Explain the sample" not in author.get(url + "/versions").text
    assert (
        editor.post(
            url + "/decision/release",
            headers=rev(editor, url),
            json={"decision_id": pending["id"], "confirm": True},
        ).status_code
        == 200
    )
    assert "Explain the sample" in author.get(url + "/versions").text
    assert "sampling unit" not in author.get(url + "/versions").text
    headers = rev(author, url)
    revised = check(author, url + "/revisions", {"text": "Revised the sample."}, 201)
    assert revised["number"] == 2 and revised["state"] == "Draft"
    assert (
        author.post(url + "/revisions", headers=headers, json={"text": "Retry"}).status_code == 412
    )
    assert editor.get(url).status_code == 404
    nv = revised["version_id"]
    assert (
        author.patch(
            url + "/response-letter",
            headers=rev(author, url),
            json={"text": "Added sampling details."},
        ).status_code
        == 200
    )
    assert upload(author, url, nv, design_pdf()).status_code == 202
    assert pdf.run_once()
    submitted = check(author, url + "/submit", {"version_id": nv})
    assert (
        author.patch(
            url + "/response-letter", headers=rev(author, url), json={"text": "Changed later."}
        ).status_code
        == 409
    )
    assert len(editor.get(url + "/versions").json()["items"]) == 2
    assert "Added sampling details." in editor.get(url + "/versions").text
    assert (
        editor.post(
            ROOT + "/editor/screen",
            headers=rev(editor, url),
            json={"manuscript_id": revised["id"], "mode": "single_blind"},
        ).status_code
        == 200
    )
    assert (
        editor.post(
            base + "/extract",
            headers=rev(editor, url),
            json={"version_id": nv, "document_id": submitted["document_id"]},
        ).status_code
        == 202
    )
    assert pdf.run_once()
    link = root + nv + "/comparison"
    diff = editor.get(link)
    assert diff.status_code == 200, diff.text
    result = diff.json()
    assert result["changes"] and result["semantic"] and len(result["concerns"]) == 1
    concern = result["concerns"][0]
    assert concern["decision"] is None and "sampling unit" in concern["text"]
    judge(nv, "concern", concern["key"], "Addressed")
    assert editor.get(link).json()["concerns"][0]["decision"]["status"] == "Addressed"
    assert author.get(link).status_code == 403
    assert editor.get(root + nv + "/disagreement").json()["count"] == 0
    assert author.get(ROOT + "/versions/" + v + "/document").content != design_pdf()
    check(author, url + "/withdraw", {"confirm": True})
    assert editor.get(link).status_code == 404
