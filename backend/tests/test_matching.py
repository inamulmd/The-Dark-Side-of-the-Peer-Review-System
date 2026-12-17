"""Synthetic evidence, real model, test PostgreSQL and isolated parser."""

import math

import pytest
from sqlalchemy import create_engine, text
from test_identity import ROOT, account
from test_identity import mailbox as mailbox
from test_manuscripts import granted, rev
from test_semantic import ME, prepare

from app.ai.recommendation import DEFAULT, combine, score_pool, validate_weights
from app.config import settings
from app.db import bind_actor, transaction
from app.workers import matching, semantic

TARGET = {
    "title": "Graphs",
    "abstract": "Machine learning",
    "keywords": ["ML", "machine learning"],
    "methodology": "",
    "cutoff": "2025-04-02",
}
BASE = {
    "name": "Synthetic",
    "domains": [],
    "tags": ["machine learning"],
    "interests": "Graphs",
    "works": [],
    "capacity": 2,
    "available": True,
    "assigned": 0,
    "reserved": 0,
    "completed": 0,
    "on_time": 0,
    "overdue": 0,
}


def vector(value):
    return [-1.0, 0.0] if value.startswith("Other") else [1.0, 0.0]


def test_arithmetic_and_missing_content():
    values = {"S": 0.75, "E": 0.6, "P": 0.7, "A": 0.5, "T": 0.5}
    full = combine(values, DEFAULT)
    assert full["score"] == pytest.approx(0.655)
    partial = combine({**values, "S": None, "P": None}, DEFAULT)
    assert partial["effective"]["E"] == pytest.approx(0.8)
    assert partial["missing"] == ["S", "P"] and partial["sparse"]
    assert partial["score"] == pytest.approx(0.58)
    assert combine({**values, "S": None}, {**DEFAULT, "S": 0.8, "E": 0, "P": 0})["score"] is None
    for bad in (
        {"S": 1},
        {**DEFAULT, "S": math.nan},
        {**DEFAULT, "S": -0.1},
        {"S": 0, "P": 0, "E": 0, "T": 1, "A": 0},
    ):
        with pytest.raises(ValueError):
            validate_weights(bad)


def test_eligibility_order_and_cold_start():
    pool = [{**BASE, "id": i} for i in "ba"]
    pool.extend(
        [
            {**BASE, "id": "c", "reserved": 1, "assigned": 1},
            {**BASE, "id": "d", "holds": ["shared_institution"]},
            {**BASE, "id": "e", "blocks": ["author"]},
            {**BASE, "id": "f", "interests": "", "tags": []},
            {**BASE, "id": "g", "tags": [], "assigned": 1},
            {**BASE, "id": "h", "available": False},
        ]
    )
    assert score_pool(TARGET, [], DEFAULT, vector) == []
    rows = score_pool(TARGET, pool, DEFAULT, vector)
    assert rows == score_pool(TARGET, pool[::-1], DEFAULT, vector)
    a, b, c, d, e, f, g, h = rows
    assert a["ranks"] == dict.fromkeys("ABCD", 1)
    assert b["ranks"] == dict.fromkeys("ABCD", 2)
    assert a["matches"] == ["machine learning"] and a["features"]["values"]["T"] == 0.5
    assert a["scores"]["D"] == pytest.approx(
        sum(v or 0 for v in a["features"]["contributions"].values())
    )
    assert (
        c["reasons"] == ["at_capacity"] and d["state"] == "hold" and f["reasons"] == ["no_content"]
    )
    assert all(not row["ranks"] for row in (c, d, e, f, h))
    assert g["keyword_basis"] == "derived" and g["features"]["sparse"]
    assert g["ranks"]["C"] == 3
    assert score_pool(TARGET, [pool[0]], DEFAULT, vector, training=[])[0]["scores"]["B"] is None


def test_prior_publications_only_and_clipped_zeros():
    work = {"published": "2024-01-01", "verified": True, "abstract": ""}
    works = [
        {**work, **change, "id": str(i)}
        for i, change in enumerate(
            [
                {"title": "Earlier"},
                {"title": "EARLIER!"},
                {"title": "Other field"},
                {"title": "Graphs"},
                {"title": "Same day", "published": TARGET["cutoff"]},
                {"title": "Future", "published": "2026-01-01"},
                {"title": "Unknown", "published": None},
                {"title": "Self reported", "verified": False},
                {"title": "Preprint", "target_equivalent": True},
            ]
        )
    ]
    row = score_pool(
        TARGET,
        [{**BASE, "id": "x", "works": works, "interests": "Other topic", "tags": ["unrelated"]}],
        DEFAULT,
        vector,
    )[0]
    assert row["features"]["values"] == {"S": 0, "E": 0, "P": 0.5, "A": 1, "T": 0.5}
    assert [w["value"] for w in row["evidence"]] == [1, 0]
    assert row["omitted"] == {
        "not_earlier": 2,
        "target_or_duplicate": 3,
        "undated": 1,
        "unverified": 1,
    }


def test_duplicated_evidence_has_one_vote():
    work = {
        "id": "0",
        "title": "Earlier study",
        "abstract": "Ranking experiments",
        "verified": True,
        "published": "2021-05-01",
    }
    pool = [
        {**BASE, "id": "a", "works": [work], "interests": "Earlier study. Ranking experiments"},
        {**BASE, "id": "b", "interests": "ML"},
    ]
    a, b = score_pool(TARGET, pool, DEFAULT, vector)
    assert a["features"]["values"]["P"] == 1 and a["features"]["values"]["S"] is None
    assert b["features"]["missing"] == ["S", "P"] and b["scores"]["C"] is None
    assert a["duplicate_profile"] and b["duplicate_profile"]


def test_editor_ranking_and_invalidation(mailbox):
    author, me = account(mailbox)
    editor, handler = granted(mailbox, "editor")
    admin, _ = granted(mailbox, "admin")
    outsider, other = granted(mailbox, "editor")
    reviewer, profile = granted(mailbox, "reviewer")
    rid = profile["id"]
    url, extraction = prepare(author, me, editor, handler, admin)
    version = extraction["version_id"]
    base = ROOT + "/ai/manuscripts/" + url.split("/")[-1]
    endpoint = base + "/recommend-reviewers"
    latest = ROOT + "/versions/" + version + "/recommendations"
    body = {"version_id": version, "k": 5}

    def request(**params):
        return editor.post(endpoint, json={**body, **params}, headers=rev(editor, url))

    assert request().status_code == 409
    assert request(k=0).status_code == 422
    assert request(weights={"S": 1}).status_code == 422
    assert (
        editor.post(
            base + "/analyze",
            json={"version_id": version, "extraction_id": extraction["id"]},
            headers=rev(editor, url),
        ).status_code
        == 202
    )
    assert semantic.run_once()
    assert (
        reviewer.patch(
            ROOT + "/profile",
            headers={"If-Match": '"1"'},
            json={
                "display_name": "Fixture ranker",
                "affiliations": [{"name": "Other Lab", "starts": "2020-01-01"}],
            },
        ).status_code
        == 200
    )
    assert (
        reviewer.patch(
            ME,
            headers=rev(reviewer, ME),
            json={"interests": "Synthetic document analysis", "expertise": ["test"]},
        ).status_code
        == 200
    )
    work = reviewer.post(
        ME + "/publications",
        headers=rev(reviewer, ME),
        json={"title": "Earlier test", "source": "Synthetic", "published": "2019-01-01"},
    ).json()

    def availability(active, capacity=3):
        return reviewer.patch(
            ME + "/availability",
            headers=rev(reviewer, ME),
            json={"available": active, "capacity": capacity},
        )

    assert availability(True).status_code == 200
    verify = ROOT + f"/reviewers/{rid}/publications/{work['id']}/verify"
    note = {"evidence": "Synthetic verification evidence"}
    assert reviewer.post(verify, json=note).status_code == 403
    assert editor.post(verify, json=note).status_code == 201
    assert editor.post(verify, json=note).status_code == 409
    assert reviewer.get(ME).json()["publications"][0]["verification"] == "verified"
    assert settings().url().database == "peerlens_test"
    owner = create_engine(settings().url(migration=True))
    with owner.begin() as conn:
        conn.execute(
            text("""
        INSERT INTO review_activity(reviewer,state,deadline,completed_at) VALUES
          (:r,'assigned',now()-interval '1 day',NULL),
          (:r,'reserved',now()+interval '1 day',NULL),
          (:r,'reserved',now()-interval '1 day',NULL),
          (:r,'completed',now()-interval '1 day',now()-interval '2 days'),
          (:r,'cancelled',now()-interval '2 days',NULL)
        """),
            {"r": rid},
        )
    assert availability(True, 1).status_code == 409
    assert editor.post(endpoint, json=body).status_code == 428
    response = request()
    assert response.status_code == 202, response.text
    loc = response.headers["location"]
    assert editor.get(loc + "/result").status_code == 409
    assert matching.run_once()
    result = editor.get(loc + "/result")
    assert result.status_code == 200, editor.get(loc).text
    assert profile["email"] not in result.text and me["email"] not in result.text
    report = result.json()
    row = next(r for r in report["candidates"] if r["id"] == rid)
    assert row["state"] == "eligible", row
    assert row["features"]["values"]["E"] == 1 and row["work_count"] == 1
    assert row["features"]["values"]["T"] == 0.6
    assert row["load"] == dict(
        assigned=1, reserved=1, capacity=3, completed=1, on_time=1, overdue=1
    )
    assert row["scores"]["D"] == pytest.approx(sum(row["features"]["contributions"].values()))
    assert editor.get(latest).json() == report
    assert request().json()["reused"]
    for denied in (author, reviewer, admin, outsider):
        assert denied.get(loc).status_code == 404
        assert denied.get(latest).status_code in (403, 404)
    with transaction() as conn:
        bind_actor(conn, other["id"], "editor")
        assert not conn.scalar(text("SELECT count(*) FROM ranking_pool(:v)"), {"v": version})
        assert not conn.scalar(
            text("SELECT count(*) FROM ranking_features WHERE run_id=:id"),
            {"id": report["job"]["id"]},
        )
    with owner.begin() as conn:
        conn.execute(
            text("INSERT INTO ranking_flags VALUES (:v,:r,'declared_conflict')"),
            {"v": version, "r": rid},
        )
    owner.dispose()
    assert editor.get(loc + "/result").status_code == 409
    assert editor.get(latest).json()["stale"]
    retry = request()
    assert not retry.json()["reused"] and matching.run_once()
    blocked = next(r for r in editor.get(latest).json()["candidates"] if r["id"] == rid)
    assert blocked["reasons"] == ["declared_conflict"] and not blocked["ranks"]
    pending = request(k=2)
    assert availability(False).status_code == 200
    assert matching.run_once()
    assert editor.get(pending.headers["location"]).json()["error_code"] == "source_changed"
    assert editor.get(retry.headers["location"] + "/result").status_code == 409
