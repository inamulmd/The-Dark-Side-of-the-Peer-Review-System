"""Reviewer-only passage indexing and deterministic hybrid retrieval."""

import json
import re
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Connection, text

from app.ai.conflict_detection import policy
from app.ai.embeddings import Window, artifacts, encoder
from app.ai.preprocessing import normalize
from app.config import settings

Data = dict[str, Any]
RUBRIC = {
    "problem": "Research problem clarity and the motivation for the question",
    "objectives": "Research objectives, questions and hypotheses",
    "contributions": "Specific contribution claims and their support within the paper",
    "methodology": "Methodology, procedure, model assumptions and design choices",
    "design": "Experimental design, controls, sampling and train test splits",
    "data": "Dataset quality, preprocessing, sample selection and bias",
    "baselines": "Comparison with baselines, controls and alternatives",
    "metrics": "Evaluation metrics and their interpretation",
    "results": "Results, findings and the conclusions drawn from them",
    "statistics": "Statistical reporting, effect sizes, uncertainty and variation",
    "limitations": "Scope, generalization and limitations",
    "clarity": "Writing clarity, terminology, figures and tables",
    "reproducibility": "Reproducibility, parameters, code and data availability",
    "ethics": "Ethics, consent, privacy and possible risks",
}


def source(conn: Connection, assignment: UUID) -> Data:
    row = (
        conn.execute(text("SELECT * FROM review_source(:a,:p)"), {"a": assignment, "p": policy()})
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(404, "Active review unavailable.")
    return dict(row)


def fingerprint(data: Data) -> str:
    return artifacts.digest(
        [
            "review-chunks-v1",
            str(data["version_id"]),
            str(data["document_id"]),
            data["sha256"],
            artifacts.FINGERPRINT,
            settings().review_chunk_tokens,
            settings().review_overlap,
            settings().nlp_max_chunks,
        ]
    )


def windows(sections: list[Data], limit: int) -> tuple[list[Data], list[Window], bool]:
    size = settings().review_chunk_tokens
    overlap = settings().review_overlap
    rows: list[Data] = []
    inputs: list[Window] = []
    for part, s in enumerate(sections):
        if s["name"] in {"References", "Front matter"}:
            continue
        raw = s["text"]
        clean, spans = normalize(raw)
        if not any(c.isalpha() for c in clean):
            continue
        encoded = encoder().tokenizer.encode(clean, add_special_tokens=False)
        ids, offsets = encoded.ids, encoded.offsets
        i = 0
        while i < len(ids):
            if len(rows) >= limit:
                return rows, inputs, True
            stop = min(len(ids), i + size)
            if stop < len(ids):
                # Prefer the last sentence boundary in the second half of the window.
                for k in range(stop - 1, i + size // 2, -1):
                    if clean[offsets[k][1] - 1] in ".?!":
                        stop = k + 1
                        break
            a, b = offsets[i][0], offsets[stop - 1][1]
            left, right = spans[a][0], spans[b - 1][1]
            rows.append(
                {
                    "ordinal": len(rows),
                    "part": part,
                    "section": s["name"],
                    "page": s["page"],
                    "start_at": left,
                    "end_at": right,
                    "quote": raw[left:right],
                    "boxes": json.dumps(s["boxes"]),
                }
            )
            inputs.append(Window(a, b, [101, *ids[i:stop], 102]))
            if stop >= len(ids):
                break
            i = max(i + 1, stop - overlap)
    return rows, inputs, False


def ensure_index(conn: Connection, assignment: UUID, data: Data) -> None:
    params = {"a": assignment, "fp": fingerprint(data)}
    if conn.scalar(
        text("SELECT 1 FROM review_chunks WHERE assignment_id=:a AND fingerprint=:fp LIMIT 1"),
        params,
    ):
        return
    rows, inputs, clipped = windows(data["sections"], settings().nlp_max_chunks)
    if not rows:
        return
    vectors = encoder().encode(inputs)
    conn.execute(
        text("""
        INSERT INTO review_chunks(assignment_id,fingerprint,ordinal,part,section,page,start_at,end_at,quote,
                                  boxes,embedding,clipped)
        VALUES(:a,:fp,:ordinal,:part,:section,:page,:start_at,:end_at,:quote,
               CAST(:boxes AS jsonb),CAST(:vector AS vector),:clipped)
        ON CONFLICT(assignment_id,fingerprint,ordinal) DO NOTHING
    """),
        [
            {**params, **r, "clipped": clipped, "vector": json.dumps(v)}
            for r, v in zip(rows, vectors, strict=True)
        ],
    )


def retrieve(
    conn: Connection, assignment: UUID, data: Data, query: str, section: str | None = None
) -> list[Data]:
    ensure_index(conn, assignment, data)
    terms = list(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))[:40]
    if not terms:
        raise ValueError("Enter a searchable phrase.")
    rows = conn.execute(
        text("""
      WITH scope AS MATERIALIZED (
        SELECT id AS chunk_id,ordinal,part,section,page,start_at,end_at,quote,boxes,clipped,
          1-(embedding <=> CAST(:vec AS vector)) AS cosine,
          ts_rank_cd(to_tsvector('english',quote),to_tsquery('english',:terms)) AS keyword
        FROM review_chunks WHERE assignment_id=:a AND fingerprint=:fp
          AND section=coalesce(:section,section)
      ), ranks AS (
        SELECT *,row_number() OVER (ORDER BY cosine DESC,ordinal) AS dense,
                 row_number() OVER (ORDER BY keyword DESC,ordinal) AS lexical FROM scope
      )
      SELECT * FROM ranks WHERE dense<=20 OR (keyword>0 AND lexical<=20)
    """),
        {
            "a": assignment,
            "fp": fingerprint(data),
            "vec": json.dumps(encoder().text(query)),
            "terms": " | ".join(terms),
            "section": section,
        },
    ).mappings()
    ranked = []
    for row in rows:
        item = dict(row)
        if row.keyword <= 0 or row.lexical > 20:
            item["lexical"] = None
        if row.dense > 20:
            item["dense"] = None
        item["fusion"] = sum(1 / (60 + item[k]) for k in ("lexical", "dense") if item[k])
        item["chunk_id"] = str(row.chunk_id)
        for k in ("version_id", "document_id", "paper", "sha256"):
            item[k] = str(data[k])
        item["encoder"] = artifacts.FINGERPRINT
        item["text_hash"] = artifacts.digest(row.quote)
        ranked.append(item)
    selected: list[Data] = []
    for item in sorted(ranked, key=lambda x: (-x["fusion"], x["ordinal"])):
        if any(
            r["part"] == item["part"]
            and r["start_at"] < item["end_at"]
            and r["end_at"] > item["start_at"]
            or r["quote"] == item["quote"]
            for r in selected
        ):
            continue
        selected.append(item)
        if len(selected) == 4:
            break
    return selected
