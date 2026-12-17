"""Case-specific, source-bound findings. An advisory path never vetoes a candidate."""

import unicodedata
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from app.ai.embeddings.artifacts import digest
from app.ai.knowledge_graph import paths
from app.config import settings

Row = dict[str, Any]


def policy() -> str:
    return digest({"version": "professional-v1", "years": settings().coauthor_years})


def cutoff(as_of: date, years: int) -> date:
    try:
        return as_of.replace(year=as_of.year - years)
    except ValueError:
        return as_of.replace(year=as_of.year - years, day=28)


def key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def findings(
    candidate: Row,
    authors: list[Row],
    affiliations: list[Row],
    links: list[Row],
    as_of: date,
    years: int,
) -> list[Row]:
    out = []

    def add(rule: str, category: str, path: list[str], sources: list[Row]) -> None:
        out.append({"rule": rule, "category": category, "path": path, "sources": sources})

    for rule in candidate["blocks"]:
        if rule in {"handling_editor", "duplicate_assignment"}:
            continue
        source = "Submitted author identity" if rule == "author" else "Recorded case restriction"
        add(rule, "confirmed", [source], [{"source": source}])
    for rule in candidate["holds"]:
        if rule in ("shared_institution", "name_overlap"):
            continue
        add(rule, "insufficient", ["Evidence incomplete"], [{"source": "Profile or case register"}])
    for index, author in enumerate(authors):
        if key(author["name"]) == key(candidate["name"]) and "author" not in candidate["blocks"]:
            add(
                "name_overlap",
                "potential",
                [author["name"]],
                [{"source": "Submitted name and reviewer profile", "author_index": index}],
            )
        for affiliation in affiliations:
            if key(author["affiliation"]) == key(affiliation["name"]):
                add(
                    "shared_institution",
                    "potential",
                    [affiliation["name"], author["name"]],
                    [
                        {
                            "source": "Submitted affiliation and current profile",
                            "author_index": index,
                            "occurred": affiliation["start"],
                            "ended": affiliation["end"],
                        }
                    ],
                )
    relevant = [
        fact
        for fact in links
        if fact["observed_at"][:10] <= as_of.isoformat()
        and (not fact["occurred"] or fact["occurred"] <= as_of.isoformat())
    ]
    for link in relevant:
        kind = link["kind"]
        author_name = authors[link["author_index"]]["name"]
        if not link["verified"] and kind != "declaration":
            category = "insufficient"
        elif kind in ("reviewer_work", "author_work"):
            continue
        elif kind in ("supervisor", "supervisee", "declaration"):
            category = "confirmed"
        elif (
            kind == "coauthor"
            and link["occurred"]
            and link["occurred"] >= cutoff(as_of, years).isoformat()
        ):
            category = "confirmed"
        else:
            category = "potential"
        add(kind, category, [link["label"], author_name], [link])
    out.extend(paths(relevant, authors, as_of))
    # Retain upstream direct holds even if the underlying profile changed between projections.
    for rule in candidate["holds"]:
        if not any(r["rule"] == rule for r in out):
            add(rule, "insufficient", ["Identity requires review"], [{"source": "Directory check"}])
    return out


def screen_pool(conn: Connection, version: UUID, authors: list[Row], pool: list[Row]) -> list[Row]:
    params = {"v": version}
    today = conn.execute(text("SELECT (now() AT TIME ZONE 'UTC')::date")).scalar_one()
    affiliations = {
        str(r.reviewer): r.affiliations
        for r in conn.execute(text("SELECT * FROM screening_affiliations(:v)"), params)
    }
    facts: dict[str, list[Row]] = {}
    for row in conn.execute(
        text("""
       SELECT reviewer,to_jsonb(l)-'reviewer'-'version_id'-'recorded_by' AS data
       FROM professional_links l WHERE version_id=:v ORDER BY observed_at,id
    """),
        params,
    ):
        facts.setdefault(str(row.reviewer), []).append(row.data)
    decisions = {
        r.finding: r.data
        for r in conn.execute(
            text("""
       SELECT finding,jsonb_build_object('result',result,'rationale',rationale,'at',created_at,
         'editor',editor,'evidence',evidence,'reviewer',reviewer) AS data
       FROM conflict_decisions WHERE version_id=:v ORDER BY created_at,id
    """),
            params,
        )
    }
    for candidate in pool:
        rid = candidate["id"]
        links = facts.get(rid, [])
        alerts = findings(
            candidate, authors, affiliations.get(rid, []), links, today, settings().coauthor_years
        )
        holds = []
        for alert in alerts:
            alert["id"] = digest([policy(), str(version), rid, candidate["name"], alert])
            decision = decisions.get(alert["id"])
            alert["resolution"] = decision
            if alert["category"] == "confirmed" or (decision and decision["result"] == "confirm"):
                if alert["rule"] not in candidate["blocks"]:
                    candidate["blocks"].append(alert["rule"])
            elif alert["category"] != "indirect" and not decision:
                holds.append(alert["rule"])
        candidate["holds"] = list(dict.fromkeys(holds))
        candidate["screening"] = {
            "findings": alerts,
            "links": links,
            "history": [d for d in decisions.values() if str(d["reviewer"]) == rid],
        }
    return pool
