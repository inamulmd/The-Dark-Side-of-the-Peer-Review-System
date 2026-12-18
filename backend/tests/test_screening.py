"""Controlled relationships, authorized sources and real PostgreSQL slot contention."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier
from time import sleep

from sqlalchemy import text
from test_identity import ROOT, account
from test_identity import mailbox as mailbox
from test_manuscripts import check, granted, rev
from test_semantic import ME, prepare

from app.ai.conflict_detection import cutoff, findings, policy
from app.ai.similarity_detection import merge, shingles
from app.db import transaction
from app.workers import matching, pdf, semantic


def test_bounded_paths_and_windows():
    authors = [{"name": "A", "affiliation": "One"}, {"name": "B", "affiliation": "Two"}]
    reviewer = {"name": "R", "blocks": [], "holds": []}

    def fact(kind, label, day="2021-02-28", **extra):
        return {
            "kind": kind,
            "label": label,
            "via": "id-42",
            "occurred": day,
            "author_index": 1,
            "verified": True,
            "observed_at": "2021-01-01",
            **extra,
        }

    links = [
        fact("coauthor", "First"),
        fact("coauthor", "Older", "2021-02-27"),
        fact("supervisor", "Lab", None),
        fact("project", "Team", None),
        fact("coauthor", "Unknown", None, verified=False),
        fact("coauthor", "Later", "2025-01-01"),
        fact("reviewer_work", "left"),
        fact("author_work", "right"),
    ]
    today = date(2024, 2, 29)
    assert cutoff(today, 3) == date(2021, 2, 28)
    alerts = findings(reviewer, authors, [], links, today, 3)
    assert [a["category"] for a in alerts] == [
        "confirmed",
        "potential",
        "confirmed",
        "potential",
        "insufficient",
        "indirect",
    ]
    assert alerts[-1]["path"] == ["left", "id-42", "right", "B"]
    assert all(a["path"][-1] == "B" for a in alerts)
    links[-1]["label"] = "left"
    assert not any(
        a["category"] == "indirect" for a in findings(reviewer, authors, [], links, today, 3)
    )
    assert merge([(1, 4), (3, 9), (12, 16)]) == [(1, 9), (12, 16)]
    assert shingles("A  b c D e.") == {"a b c d e": [(0, 10)]}


def participant(mailbox, lab="Second Lab"):
    client, me = granted(mailbox, "reviewer")
    assert (
        client.patch(
            ROOT + "/profile",
            headers={"If-Match": '"1"'},
            json={
                "display_name": "Independent " + me["id"][:8],
                "affiliations": [{"name": lab, "starts": "2020-01-01"}],
            },
        ).status_code
        == 200
    )
    assert (
        client.patch(
            ME,
            headers=rev(client, ME),
            json={"interests": "Document extraction and analysis", "expertise": ["test"]},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            ME + "/availability", headers=rev(client, ME), json={"available": True, "capacity": 1}
        ).status_code
        == 200
    )
    return client, me["id"]


def manuscript(mailbox, mode="single_blind"):
    author, me = account(mailbox)
    editor, handler = granted(mailbox, "editor")
    admin, _ = granted(mailbox, "admin")
    url, extraction = prepare(author, me, editor, handler, admin, mode)
    version = extraction["version_id"]
    base = ROOT + "/ai/manuscripts/" + url.split("/")[-1]
    queued = editor.post(
        base + "/analyze",
        json={"version_id": version, "extraction_id": extraction["id"]},
        headers=rev(editor, url),
    )
    assert queued.status_code == 202 and semantic.run_once()
    return author, editor, url, version, base


def rank(editor, url, v, base):
    res = editor.post(
        base + "/recommend-reviewers", json={"version_id": v}, headers=rev(editor, url)
    )
    assert res.status_code == 202, res.text
    if not res.json()["reused"]:
        assert matching.run_once()
    report = editor.get(res.headers["location"] + "/result")
    assert report.status_code == 200, report.text
    return res.json()["id"]


def invitation(v, rid, run):
    now = datetime.now(UTC)
    return {
        "candidate_id": rid,
        "version_id": v,
        "run_id": run,
        "expires": (now + timedelta(days=2)).isoformat(),
        "deadline": (now + timedelta(days=10)).isoformat(),
    }


def test_holds_and_comparison_scope(mailbox):
    reviewer, rid = participant(mailbox, "Test institution")
    author, editor, url, v, base = manuscript(mailbox)
    other, _ = granted(mailbox, "editor")
    path = ROOT + "/editor/versions/" + v

    def screen():
        response = editor.post(base + "/check-conflicts", json={"version_id": v})
        assert response.status_code == 200, response.text
        return next(r for r in response.json()["items"] if r["id"] == rid)

    assert screen()["state"] == "hold"
    decision = {
        "version_id": v,
        "reviewer": rid,
        "rationale": "Independent units checked",
        "result": "clear",
    }
    resolve = ROOT + "/editor/conflicts/" + screen()["findings"][0]["id"] + "/resolve"
    assert other.post(resolve, json=decision).status_code == 404
    assert editor.post(resolve, json=decision).status_code == 201
    assert editor.post(resolve, json=decision).status_code == 409
    assert screen()["state"] == "eligible"
    run = rank(editor, url, v, base)
    link = {
        "reviewer": rid,
        "author_index": 0,
        "kind": "supervisor",
        "label": "Adviser",
        "source": "Synthetic evidence",
        "verified": True,
    }
    assert editor.post(path + "/relationships", json=link).status_code == 201
    blocked = screen()
    assert blocked["state"] == "excluded"
    hard = next(a for a in blocked["findings"] if a["category"] == "confirmed")
    assert (
        editor.post(
            ROOT + "/editor/conflicts/" + hard["id"] + "/resolve", json=decision
        ).status_code
        == 409
    )
    assert (
        editor.post(
            ROOT + "/editor/assign-reviewer", headers=rev(editor, url), json=invitation(v, rid, run)
        ).status_code
        == 409
    )
    for denied in (author, reviewer, other):
        assert denied.get(path + "/conflicts").status_code in (403, 404)
    compare = base + "/check-similarity"
    assert editor.post(compare, json={"version_id": v}).status_code == 409
    source = {
        "title": "Other synthetic source",
        "source": "Test excerpt",
        "page": 7,
        "section": "Methods",
        "passage": "The fixture uses a ruled table.",
        "rights": "Original test material",
        "authorized": True,
    }
    assert editor.post(path + "/sources", json={**source, "authorized": False}).status_code == 422
    assert (
        editor.post(path + "/sources", json={**source, "section": "References"}).status_code == 422
    )
    result = editor.post(path + "/sources", json=source)
    assert result.status_code == 201, result.text
    compared = editor.post(compare, json={"version_id": v})
    assert compared.status_code == 200, compared.text
    report = compared.json()
    assert 0 < report["covered"] <= report["body"] and report["references_skipped"] == 1
    assert any(
        r["source"]["page"] == 7
        and r["target"]["section"] == "Methodology"
        and r["target_spans"]
        and r["source_spans"]
        and r["semantic"] > 0
        for r in report["items"]
    )
    download = path + "/similarity?download=true"
    assert editor.get(download).json() == report
    for denied in (author, reviewer, other):
        assert denied.get(download).status_code in (403, 404)
        assert denied.get(path + "/sources").status_code in (403, 404)
    assert editor.delete(path + "/sources/" + result.json()["id"]).status_code == 204
    assert editor.get(download).status_code == 404


def test_last_slot_and_late_declaration(mailbox):
    reviewer, rid = participant(mailbox)
    cases = [manuscript(mailbox), manuscript(mailbox)]
    requests = []
    for _, editor, url, v, base in cases:
        requests.append((editor, rev(editor, url), invitation(v, rid, rank(editor, url, v, base))))
    barrier = Barrier(2)

    def race(req):
        client, headers, params = req
        barrier.wait(timeout=10)
        return client.post(ROOT + "/editor/assign-reviewer", headers=headers, json=params)

    with ThreadPoolExecutor(max_workers=2) as workers:
        responses = list(workers.map(race, requests))
    assert sorted(r.status_code for r in responses) == [201, 409], [r.text for r in responses]
    win = next(i for i, r in enumerate(responses) if r.status_code == 201)
    author, editor, url, v, base = cases[win]
    key = responses[win].json()["id"]
    document = ROOT + "/versions/" + v + "/document"
    ticket = ROOT + "/invitations/" + key
    assert reviewer.get(document).status_code == 404
    assert cases[1 - win][1].get(ticket).status_code == 404
    assert author.get(ticket).status_code == 403
    assert reviewer.get(ticket).json()["reviewer_name"] is None
    assert reviewer.post(ticket + "/respond", json={"action": "accept"}).status_code == 422
    accept = {"action": "accept", "conflict_attestation": True}
    result = reviewer.post(ticket + "/respond", json=accept)
    assert result.status_code == 200, result.text
    assert reviewer.post(ticket + "/respond", json=accept).status_code == 409
    assert reviewer.get(document, headers={"Range": "bytes=0-3"}).content == b"%PDF"
    assert reviewer.get(url).status_code in (403, 404)
    assert (
        reviewer.post(
            ROOT + "/assignments/" + key + "/declare-conflict",
            json={"reason": "Previously unknown collaboration"},
        ).status_code
        == 201
    )
    assert reviewer.get(document).status_code == 404
    assert editor.get(ticket).json()["state"] == "conflict"
    assert "declared_conflict" in next(
        r["reasons"]
        for r in editor.get(ROOT + "/editor/versions/" + v + "/conflicts").json()["items"]
        if r["id"] == rid
    )


def test_recheck_replacement_and_withdrawal(mailbox):
    reviewer, rid = participant(mailbox)
    other, second = participant(mailbox)
    author, editor, url, v, base = manuscript(mailbox)

    def invite(r, replace=None):
        payload = invitation(v, r, rank(editor, url, v, base))
        endpoint = ROOT + "/editor/assign-reviewer"
        if replace:
            payload.update(previous_id=replace, reason="Different expertise needed")
            endpoint = ROOT + "/editor/reassign-reviewer"
        return editor.post(endpoint, headers=rev(editor, url), json=payload)

    def respond(client, key, action="accept"):
        return client.post(
            ROOT + "/invitations/" + key + "/respond",
            json={"action": action, "conflict_attestation": action == "accept"},
        )

    short = invitation(v, rid, rank(editor, url, v, base))
    headers = rev(editor, url)
    short["expires"] = (datetime.now(UTC) + timedelta(seconds=2)).isoformat()
    ticket = editor.post(ROOT + "/editor/assign-reviewer", headers=headers, json=short)
    assert ticket.status_code == 201, ticket.text
    sleep(2.1)
    assert respond(reviewer, ticket.json()["id"]).status_code == 409
    assert reviewer.get(ROOT + "/invitations/" + ticket.json()["id"]).json()["state"] == "expired"
    assert editor.get(url + "/decision").json()["outstanding"] == 0
    first = invite(rid).json()["id"]
    assert editor.get(url + "/decision").json()["outstanding"] == 1
    assert respond(reviewer, first, "decline").status_code == 200
    first = invite(rid).json()["id"]
    assert respond(reviewer, first).status_code == 200
    document = ROOT + "/versions/" + v + "/document"
    assert reviewer.get(document).status_code == 200
    for kind, label in (("reviewer_work", "Work 1"), ("author_work", "Work 2")):
        entry = {
            "kind": kind,
            "label": label,
            "via": "Verified C",
            "author_index": 0,
            "reviewer": rid,
            "source": "Synthetic fixture",
            "occurred": "2018-01-01",
            "verified": True,
        }
        assert (
            editor.post(ROOT + "/editor/versions/" + v + "/relationships", json=entry).status_code
            == 201
        )
    assert reviewer.get(document).status_code == 200
    assert invite(second, "00000000-0000-0000-0000-000000000000").status_code == 404
    assert reviewer.get(document).status_code == 200
    replacement = invite(second, first)
    assert replacement.status_code == 201, replacement.text
    assert reviewer.get(document).status_code == 404
    assert (
        other.patch(
            ROOT + "/profile",
            headers={"If-Match": '"2"'},
            json={"affiliations": [{"name": "Test institution", "starts": "2020-01-01"}]},
        ).status_code
        == 200
    )
    assert respond(other, replacement.json()["id"]).status_code == 409
    with transaction() as conn:
        pdf.worker(conn)
        conn.execute(text("SELECT retire_offers(:p)"), {"p": policy()})
    assert (
        editor.get(ROOT + "/invitations/" + replacement.json()["id"]).json()["state"] == "revoked"
    )
    manual = invite(rid).json()["id"]
    revoke = {"version_id": v, "target_id": manual, "reason": "Withdrawn by editor"}
    assert editor.post(ROOT + "/editor/revoke", json=revoke).status_code == 200
    assert editor.post(ROOT + "/editor/revoke", json=revoke).status_code == 409
    again = invite(rid).json()["id"]
    assert respond(reviewer, again).status_code == 200
    check(author, url + "/withdraw", {"confirm": True})
    assert reviewer.get(document).status_code == 404
    assert reviewer.get(ROOT + "/invitations/" + again).json()["state"] == "revoked"
