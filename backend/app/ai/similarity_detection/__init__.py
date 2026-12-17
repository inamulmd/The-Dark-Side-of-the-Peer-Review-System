"""Evidence alignment against a small, already authorized set of source excerpts."""

import math
import re
from typing import Any

from app.ai.embeddings import encoder
from app.ai.preprocessing import normalize
from app.ai.recommendation import cosine, grams, idf, lexical

Row = dict[str, Any]
CITATION = re.compile(r"\[\d+(?:[\s,–-]*\d+)*\]|\([^)]{1,75}\b(?:19|20)\d{2}[a-z]?\)")
QUOTED = re.compile(r'["“][^"”]{3,}["”]')
WORD = re.compile(r"\w+", re.UNICODE)


def merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    result: list[tuple[int, int]] = []
    for a, b in sorted(spans):
        if result and a <= result[-1][1]:
            result[-1] = (result[-1][0], max(b, result[-1][1]))
        else:
            result.append((a, b))
    return result


def shingles(raw: str) -> dict[str, list[tuple[int, int]]]:
    value, offsets = normalize(raw)
    tokens = list(WORD.finditer(value))
    groups: dict[str, list[tuple[int, int]]] = {}
    for i in range(len(tokens) - 4):
        phrase = " ".join(m.group().casefold() for m in tokens[i : i + 5])
        groups.setdefault(phrase, []).append(
            (offsets[tokens[i].start()][0], offsets[tokens[i + 4].end() - 1][1])
        )
    return groups


def paired(left: Row, right: Row) -> Row:
    a, b = left["terms"], right["terms"]
    shared = a.keys() & b.keys()
    union = a.keys() | b.keys()
    lex_a, lex_b = left["lex"], right["lex"]
    return {
        "jaccard": len(shared) / len(union) if union else 0.0,
        "tfidf": math.fsum(lex_a[k] * lex_b.get(k, 0.0) for k in lex_a),
        "semantic": cosine(left["vector"], right["vector"]) or 0.0,
        "target_spans": merge([s for k in shared for s in a[k]]),
        "source_spans": merge([s for k in shared for s in b[k]]),
    }


def compare(chunks: list[Row], sources: list[Row], sections: list[Row]) -> Row:
    vocabulary = idf(grams(s["passage"]) for s in sources)

    def features(value: str, vector: list[float]) -> Row:
        return {"terms": shingles(value), "vector": vector, "lex": lexical(value, vocabulary)}

    prepared = [features(s["passage"], encoder().text(normalize(s["passage"])[0])) for s in sources]
    matches: list[Row] = []
    ranges: dict[int, list[tuple[int, int]]] = {}
    for chunk in chunks:
        raw = chunk["quote"]
        left = features(raw, chunk["vector"])
        scored = [paired(left, b) for b in prepared]
        for channel in ("jaccard", "tfidf", "semantic"):
            order = sorted(
                range(len(scored)), key=lambda i: (-scored[i][channel], sources[i]["id"])
            )
            for rank, i in enumerate(order, 1):
                if scored[i][channel] > 0:
                    scored[i]["fusion"] = scored[i].get("fusion", 0.0) + 1 / (60 + rank)
        for i, result in enumerate(scored):
            if not result["target_spans"] and result["tfidf"] < 0.45 and result["semantic"] < 0.65:
                continue
            part = chunk["part"]
            start = chunk["start_at"]
            ranges.setdefault(part, []).extend(
                (start + a, start + b) for a, b in result["target_spans"]
            )
            matches.append(
                {
                    **result,
                    "source": sources[i],
                    "target": {
                        **{k: v for k, v in chunk.items() if k != "vector"},
                        "section_boxes": sections[part].get("boxes", []),
                    },
                    "quoted": bool(QUOTED.search(raw)),
                    "cited": bool(CITATION.search(raw)),
                    "kind": "shared wording"
                    if result["target_spans"]
                    else "possible paraphrase"
                    if result["semantic"] >= 0.65
                    else "similar vocabulary",
                }
            )
    matches.sort(
        key=lambda r: (-r["fusion"], -r["semantic"], r["target"]["ordinal"], r["source"]["id"])
    )
    covered = sum(b - a for spans in ranges.values() for a, b in merge(spans))
    total = sum(len(s["text"]) for s in sections if s["name"] not in {"References", "Front matter"})
    if not total:
        total = sum(len(s["text"]) for s in sections if s["name"] != "References")
    return {
        "items": matches[:50],
        "pairs": len(matches),
        "covered": covered,
        "body": total,
        "documents": len({s["title"].casefold() for s in sources}),
        "excerpts": len(sources),
        "chunks": len(chunks),
        "references_skipped": sum(s["name"] == "References" for s in sections),
        "thresholds": {"tfidf": 0.45, "semantic": 0.65, "shared_words": 5},
        "note": "Text similarity alone cannot establish plagiarism. Inspect the source and attribution.",
    }
