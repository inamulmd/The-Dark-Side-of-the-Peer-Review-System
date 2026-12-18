"""Real version boundaries and independent actors in the disposable service pair."""

import base64

from test_identity import ROOT
from test_identity import mailbox as mailbox
from test_manuscripts import granted, rev
from test_reviews import DRAFT, REVIEWS
from test_screening import invitation, manuscript, participant, rank

ANALYTICS = ROOT + "/editor/analytics"


def submit(client, ticket):
    path = REVIEWS + "/" + client.post(REVIEWS, json={"assignment_id": ticket}).json()["id"]
    draft = {
        **DRAFT,
        "comments": [
            {"body": "Clarify data collection."},
            {"body": "Private concern", "audience": "editor"},
        ],
    }
    assert client.patch(path, headers=rev(client, path), json=draft).status_code == 200
    assert (
        client.post(path + "/submit", headers=rev(client, path), json={"attest": True}).status_code
        == 200
    )
    return path


def test_blind_and_decision(mailbox):
    people = [participant(mailbox, lab) for lab in ("Distinct Lab", "Independent Lab")]
    author, editor, url, v, base = manuscript(mailbox, "double_blind")
    other, _ = granted(mailbox, "editor")
    doc = ROOT + "/versions/" + v + "/document"
    original = author.get(doc).content
    blind = ROOT + "/editor/versions/" + v + "/blind-copy"

    def post(path, body):
        return editor.post(path, json=body, headers=rev(editor, url))

    def invite(rid):
        return post(
            ROOT + "/editor/assign-reviewer", invitation(v, rid, rank(editor, url, v, base))
        )

    assert invite(people[0][1]).status_code == 409
    assert editor.get(blind).status_code == 200
    for c in [author, people[0][0], other]:
        assert c.get(blind).status_code in (403, 404)
    clean = dict(
        body="Methods. A masked study of retrieval across synthetic collections.",
        summary="A masked study of retrieval.",
    )
    assert post(blind, {**clean, "summary": "Email author@example.org"}).status_code == 422
    preview = post(blind, clean)
    assert preview.status_code == 200, preview.text[:200]
    confirm = {**clean, "checked": True, "digest": preview.json()["digest"]}
    assert post(blind, {**confirm, "body": "Changed the approved content."}).status_code == 409
    assert post(blind, confirm).status_code == 200
    assert post(blind, confirm).status_code == 409
    board = url + "/decision"
    for reviewer, rid in people:
        offer = invite(rid)
        assert offer.status_code == 201, offer.text
        a = offer.json()["id"]
        assert reviewer.get(doc).status_code == 404
        inbox = reviewer.get(ROOT + "/invitations").json()["items"][0]
        assert inbox["title"] == "Anonymous submission" and inbox["abstract"] == clean["summary"]
        assert (
            reviewer.post(
                ROOT + "/invitations/" + a + "/respond",
                json={"action": "accept", "conflict_attestation": True},
            ).status_code
            == 200
        )
        copy = reviewer.get(doc).content
        assert copy != original and copy == base64.b64decode(preview.json()["pdf"])
        found = reviewer.post(ROOT + "/assignments/" + a + "/evidence", json={"q": "masked study"})
        assert found.status_code == 200, found.text
        assert found.json()["items"][0]["quote"] == clean["body"]
        assert "ruled table" not in found.text
        submit(reviewer, a)
        assert reviewer.get(doc).status_code == 404
        if reviewer == people[0][0]:
            assert (
                post(board, dict(outcome="Accepted", rationale="Meets the criteria.")).status_code
                == 409
            )
    stats = editor.get(ANALYTICS)
    assert stats.status_code == 200, stats.text
    assert stats.json()["counts"]["awaiting decision"] == 1
    assert other.get(ANALYTICS).json()["total"] == 0
    assert author.get(ANALYTICS).status_code == 403
    assert editor.get(ANALYTICS + "?q=zzzzzzz").json()["total"] == 0
    assert editor.get(ANALYTICS + "?download=true").headers["content-disposition"]
    ctx = editor.get(board).json()
    assert len(ctx["choices"]) == 4 and "Private concern" not in str(ctx)
    payload = dict(
        outcome="Accepted",
        rationale="Both reports support the revised argument.",
        selected=[ctx["choices"][1]["key"]],
        panel=ctx["panel"],
    )
    assert post(board, {**payload, "selected": ["unrelated"]}).status_code == 422
    d = post(board, payload)
    assert d.status_code == 201, d.text
    assert post(board, payload).status_code == 409
    assert author.get(board).status_code == 403
    assert payload["rationale"] not in author.get(url + "/versions").text
    assert (
        author.post(url + "/withdraw", json={"confirm": True}, headers=rev(author, url)).status_code
        == 409
    )
    confirmation = dict(decision_id=d.json()["id"], confirm=True)
    assert post(board + "/release", {**confirmation, "confirm": False}).status_code == 422
    headers = rev(editor, url)
    for _ in range(2):
        result = editor.post(board + "/release", headers=headers, json=confirmation)
        assert result.status_code == 200, result.text
    package = author.get(url + "/versions").json()["items"][0]["released"]
    assert package["outcome"] == "Accepted" and package["feedback"] == [
        dict(label="Reviewer 1", body="Clarify data collection.")
    ]
    assert "Private concern" not in str(package) and DRAFT["private_note"] not in str(package)
    notices = author.get(ROOT + "/notifications").json()["items"]
    assert sum(n["kind"] == "decision_released" for n in notices) == 1
    assert post(url + "/archive", {}).status_code == 200
    assert author.get(doc).content == original


def test_open_consent_and_late_conflict(mailbox):
    reviewer, rid = participant(mailbox)
    author, editor, url, v, base = manuscript(mailbox, "open")
    offer = editor.post(
        ROOT + "/editor/assign-reviewer",
        json=invitation(v, rid, rank(editor, url, v, base)),
        headers=rev(editor, url),
    )
    assert offer.status_code == 201, offer.text
    a = offer.json()["id"]
    link = ROOT + "/invitations/" + a + "/respond"
    accept = dict(action="accept", conflict_attestation=True)
    assert reviewer.post(link, json=accept).status_code == 422
    assert reviewer.post(link, json={**accept, "open_consent": True}).status_code == 200
    path = submit(reviewer, a)
    board = url + "/decision"
    first = editor.get(board).json()["choices"][0]
    assert first["label"].startswith("Independent")
    proposal = editor.post(
        board,
        json=dict(outcome="Major revision", rationale="Check the table.", selected=[first["key"]]),
        headers=rev(editor, url),
    ).json()
    assert (
        reviewer.post(
            path + "/declare-conflict",
            json={"reason": "Collaboration discovered"},
            headers=rev(reviewer, path),
        ).status_code
        == 201
    )
    confirmation = {"decision_id": proposal["id"], "confirm": True}
    assert (
        editor.post(board + "/release", json=confirmation, headers=rev(editor, url)).status_code
        == 409
    )
    assert (
        editor.post(board + "/cancel", json=confirmation, headers=rev(editor, url)).status_code
        == 200
    )
    assert author.get(url + "/versions").json()["items"][0]["released"] is None
