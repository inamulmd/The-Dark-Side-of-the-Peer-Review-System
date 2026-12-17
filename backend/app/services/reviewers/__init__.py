"""Separate opt-in expertise from private accounts and declared availability."""

import re
import unicodedata
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.accounts import check_revision
from app.db import audit

Data = dict[str, Any]


def canonical(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def doi_key(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    handle = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.strip().lower())
    if not re.fullmatch(r"10\.\d{4,9}/[^\s\x00]+", handle):
        raise HTTPException(422, "Enter a DOI or leave it blank.")
    return handle


def own(conn: Connection, key: UUID) -> Data:
    row = (
        conn.execute(
            text("""
      SELECT interests,available,capacity,revision FROM reviewer_profiles WHERE account=:key
    """),
            {"key": key},
        )
        .mappings()
        .first()
    )
    profile: Data = (
        dict(row) if row else {"interests": "", "revision": 0, "available": False, "capacity": 1}
    )
    profile.update(id=key, expertise=[], keywords=[], domain_ids=[], domains=[])
    for tag in conn.execute(
        text("""
      SELECT kind,label,domain_id FROM reviewer_tags WHERE account=:key ORDER BY label
    """),
        {"key": key},
    ):
        if tag.kind == "domain":
            profile["domain_ids"].append(tag.domain_id)
            profile["domains"].append(tag.label)
        else:
            profile["keywords" if tag.kind == "keyword" else "expertise"].append(tag.label)
    profile["publications"] = [
        dict(r)
        for r in conn.execute(
            text("""
        SELECT id,title,abstract,doi,published,source,
          CASE WHEN EXISTS (SELECT FROM publication_checks WHERE publication_id=publications.id)
          THEN 'verified' ELSE 'self_reported' END AS verification
        FROM publications WHERE account=:key ORDER BY id
    """),
            {"key": key},
        ).mappings()
    ]
    return profile


def representation(conn: Connection, key: UUID) -> Data:
    info = own(conn, key)
    return {
        "profile": "\n".join(
            filter(
                None, [info["interests"], *info["expertise"], *info["keywords"], *info["domains"]]
            )
        ),
        "publications": [
            {"id": str(w["id"]), "text": w["title"] + "\n" + w["abstract"]}
            for w in info["publications"]
        ],
    }


def lock(conn: Connection, key: UUID, revision: str | None) -> None:
    value = conn.scalar(
        text("SELECT revision FROM reviewer_profiles WHERE account=:key FOR UPDATE"), {"key": key}
    )
    check_revision(revision, int(value or 0))
    if value is None:
        conn.execute(
            text("INSERT INTO reviewer_profiles(account,revision) VALUES (:key,0)"), {"key": key}
        )


def changed(conn: Connection, key: UUID, event: str, *, invalidate: bool = True) -> None:
    conn.execute(
        text("UPDATE reviewer_profiles SET revision=revision+1 WHERE account=:key"), {"key": key}
    )
    if invalidate:
        conn.execute(
            text("""
          UPDATE semantic_jobs SET status='obsolete',lease_until=NULL WHERE reviewer=:key AND status<>'obsolete'
        """),
            {"key": key},
        )
    audit(conn, key, event)


def save(conn: Connection, key: UUID, fields: Data) -> None:
    if not fields:
        raise HTTPException(422, "Provide at least one expertise field.")
    if "interests" in fields:
        conn.execute(
            text("UPDATE reviewer_profiles SET interests=:value WHERE account=:key"),
            {"value": fields["interests"], "key": key},
        )
    for field, kind in (
        ("expertise", "expertise"),
        ("keywords", "keyword"),
        ("domain_ids", "domain"),
    ):
        if field not in fields:
            continue
        conn.execute(
            text("DELETE FROM reviewer_tags WHERE account=:key AND kind=:kind"),
            {"key": key, "kind": kind},
        )
        seen = set()
        for value in fields[field]:
            label = value
            if kind == "domain":
                label = conn.scalar(
                    text("SELECT name FROM domains WHERE active AND id=:v"), {"v": value}
                )
            if not label or canonical(label) in seen:
                raise HTTPException(422, "Use distinct tags and active domains.")
            seen.add(canonical(label))
            conn.execute(
                text("""
              INSERT INTO reviewer_tags(account,kind,label,domain_id) VALUES (:key,:kind,:label,:domain)
            """),
                {
                    "key": key,
                    "kind": kind,
                    "label": label,
                    "domain": value if kind == "domain" else None,
                },
            )
    changed(conn, key, "expertise_saved")
