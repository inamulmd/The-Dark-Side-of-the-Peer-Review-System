"""Deterministic eligibility and four ranking methods on one version-scoped snapshot."""

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from app.ai.classification import STOP
from app.ai.embeddings.artifacts import digest

Row = dict[str, Any]
Vector = list[float]
Embed = Callable[[str], Vector]
DEFAULT = {"S": 0.40, "E": 0.25, "P": 0.15, "A": 0.10, "T": 0.10}
METHODS = ("A", "B", "C", "D")
ALIASES = {
    "ml": "machine learning",
    "ai": "artificial intelligence",
    "dl": "deep learning",
    "nlp": "natural language processing",
    "cv": "computer vision",
    "iot": "internet of things",
    "cnn": "convolutional neural network",
    "cnns": "convolutional neural network",
    "llm": "large language model",
    "llms": "large language model",
    "ir": "information retrieval",
}
POLICY = digest(
    {
        "revision": "ranking-v1",
        "aliases": ALIASES,
        "stop": sorted(STOP),
        "fields": [25, 50, 15, 10],
        "top_works": 3,
        "prior": [2, 2],
    }
)
TOKEN = re.compile(r"[^\W_]+(?:[+#]+)?", re.UNICODE)


def words(value: str) -> list[str]:
    return TOKEN.findall(unicodedata.normalize("NFKC", value).casefold())


def canonical(value: str) -> str:
    phrase = " ".join(words(value))
    return ALIASES.get(phrase, phrase)


def concepts(values: Iterable[str]) -> set[str]:
    return {term for value in values if (term := canonical(value))}


def grams(value: str) -> Counter[str]:
    terms = [w for w in words(value) if w not in STOP]
    return Counter([*terms, *(a + " " + b for a, b in zip(terms, terms[1:], strict=False))])


def idf(records: Iterable[Iterable[str]]) -> dict[str, float]:
    count = 0
    df: Counter[str] = Counter()
    for record in records:
        count += 1
        df.update(set(record))
    return {k: 1 + math.log((1 + count) / (1 + freq)) for k, freq in df.items()}


def lexical(value: str, weights: dict[str, float]) -> dict[str, float]:
    scaled = {w: n * weights[w] for w, n in grams(value).items() if w in weights}
    length = math.hypot(*scaled.values())
    return {w: x / length for w, x in scaled.items()} if length else {}


def cosine(a: Vector, b: Vector) -> float | None:
    size = math.hypot(*a) * math.hypot(*b)
    if not size:
        return None
    score = math.fsum(x * y for x, y in zip(a, b, strict=True)) / size
    if not math.isfinite(score):
        raise ValueError("Invalid embedding")
    return max(-1.0, min(1.0, score))


def clipped(score: float | None) -> float | None:
    return max(0.0, score) if score is not None else None


def manuscript(fields: Row, embed: Embed) -> Vector:
    vectors = []
    for field, weight in (
        ("title", 0.25),
        ("abstract", 0.50),
        ("keywords", 0.15),
        ("methodology", 0.10),
    ):
        value = fields.get(field, "")
        if isinstance(value, list):
            value = ", ".join(value)
        if value.strip():
            vectors.append([weight * x for x in embed(value)])
    pooled = [math.fsum(items) for items in zip(*vectors, strict=True)]
    norm = math.hypot(*pooled)
    return [x / norm for x in pooled] if norm else []


def validate_weights(weights: dict[str, float]) -> None:
    if (
        set(weights) != set(DEFAULT)
        or any(not math.isfinite(x) or x < 0 or x > 1 for x in weights.values())
        or not math.isclose(math.fsum(weights.values()), 1, rel_tol=0, abs_tol=1e-9)
        or not any(weights[k] > 0 for k in "SEP")
    ):
        raise ValueError("Weights must sum to one and include content.")


def combine(values: dict[str, float | None], weights: dict[str, float]) -> Row:
    validate_weights(weights)
    observed = [k for k in "SEP" if values[k] is not None]
    budget = math.fsum(weights[k] for k in "SEP")
    mass = math.fsum(weights[k] for k in observed)
    effective = {k: weights[k] * budget / mass if k in observed and mass else 0.0 for k in "SEP"}
    effective.update(A=weights["A"], T=weights["T"])
    contributions = {k: effective[k] * v if v is not None else None for k, v in values.items()}
    score = math.fsum(x for x in contributions.values() if x is not None) if mass else None
    return {
        "values": values,
        "effective": effective,
        "contributions": contributions,
        "score": score,
        "missing": [k for k in "SEP" if k not in observed],
        "sparse": len(observed) < 2,
    }


def prior_works(target: Row, candidate: Row) -> tuple[list[Row], dict[str, int]]:
    cutoff = date.fromisoformat(target["cutoff"])
    titles = concepts([target["title"], target.get("submitted_title", "")])
    dois = set()
    kept = []
    skipped: Counter[str] = Counter()
    for work in sorted(candidate.get("works", []), key=lambda w: w["id"]):
        title = canonical(work["title"])
        doi = work.get("doi")
        if not work.get("verified"):
            skipped["unverified"] += 1
        elif not work.get("published"):
            skipped["undated"] += 1
        elif date.fromisoformat(work["published"]) >= cutoff:
            skipped["not_earlier"] += 1
        elif title in titles or (doi and doi in dois) or work.get("target_equivalent"):
            skipped["target_or_duplicate"] += 1
        else:
            titles.add(title)
            if doi:
                dois.add(doi)
            kept.append(work)
    return kept, dict(skipped)


def interests(candidate: Row) -> str:
    """Do not count a pasted publication or a verbatim tag list as another signal."""
    value = candidate["interests"].strip()
    if not value:
        return ""
    text = canonical(value)
    labels = concepts(candidate["tags"])
    if not text or (labels and concepts(re.split(r"[,;\n]", value)) == labels):
        return ""
    for work in candidate.get("works", []):
        if text in concepts(
            [work["title"], work["abstract"], work["title"] + " " + work["abstract"]]
        ):
            return ""
    return str(value)


def disposition(candidate: Row) -> tuple[str, list[str]]:
    blocked = list(candidate.get("blocks", []))
    if not candidate.get("available", False):
        blocked.append("unavailable")
    if candidate["capacity"] <= candidate["assigned"] + candidate["reserved"]:
        blocked.append("at_capacity")
    holds = list(candidate.get("holds", []))
    return ("excluded" if blocked else "hold" if holds else "eligible", blocked + holds)


def score_pool(
    target: Row,
    pool: list[Row],
    weights: dict[str, float],
    embed: Embed,
    *,
    training: list[Row] | None = None,
) -> list[Row]:
    """The live index fits IDF on eligible profiles only. Offline callers pass a frozen fit set."""
    validate_weights(weights)
    eligible = [r for r in pool if disposition(r)[0] == "eligible"]
    fit = eligible if training is None else training
    vocabulary = idf(grams(value) for r in fit if (value := interests(r)))
    tag_index = [concepts(r["tags"]) for r in fit if r["tags"]]
    term_weights = idf(tag_index)
    unseen = 1 + math.log(1 + len(tag_index))
    names = concepts(target["keywords"])
    paper_text = "\n".join((target["title"], target["abstract"])).strip()
    query = lexical(paper_text, vocabulary)
    q = manuscript(target, embed) if eligible else []
    simple = embed(paper_text) if eligible and paper_text else []
    output = []
    for r in sorted(pool, key=lambda row: row["id"]):
        state, reasons = disposition(r)
        result: Row = {
            "id": r["id"],
            "name": r["name"],
            "domains": r["domains"],
            "state": state,
            "reasons": reasons,
            "scores": dict.fromkeys(METHODS),
            "ranks": {},
            "load": {
                k: r[k]
                for k in ("assigned", "reserved", "capacity", "overdue", "completed", "on_time")
            },
        }
        output.append(result)
        if state != "eligible":
            continue
        tags = concepts(r["tags"])
        matches = sorted(tags & names)
        observed = bool(tags and names)

        def weight(term: str) -> float:
            return term_weights.get(term, unseen)

        coverage = (
            math.fsum(weight(k) for k in matches) / math.fsum(weight(k) for k in sorted(names))
            if observed
            else None
        )
        profile = interests(r)
        profile_vector = embed(profile) if profile else []
        raw = cosine(q, profile_vector)
        works, omitted = prior_works(target, r)
        evidence = []
        for work in works:
            similarity = cosine(q, embed((work["title"] + "\n" + work["abstract"]).strip()))
            if similarity is not None:
                evidence.append(
                    {
                        "id": work["id"],
                        "title": work["title"],
                        "published": work["published"],
                        "cosine": similarity,
                        "value": max(0.0, similarity),
                    }
                )
        evidence.sort(key=lambda w: (-w["value"], w["id"]))
        support = (
            math.fsum(w["value"] for w in evidence[:3]) / min(len(evidence), 3)
            if evidence
            else None
        )
        load = r["assigned"] + r["reserved"]
        availability = (r["capacity"] - load) / r["capacity"]
        features = combine(
            {
                "S": clipped(raw),
                "E": coverage,
                "P": support,
                "A": availability,
                "T": (r["on_time"] + 2) / (r["completed"] + 4),
            },
            weights,
        )
        result.update(
            features=features,
            matches=matches,
            profile=profile,
            duplicate_profile=bool(r["interests"].strip() and not profile),
            raw_cosine=raw,
            evidence=evidence[:3],
            work_count=len(evidence),
            omitted=omitted,
            concepts=[{"term": k, "weight": weight(k)} for k in sorted(names)],
        )
        if len(features["missing"]) == 3:
            result.update(state="excluded", reasons=["no_content"])
            continue
        if observed:
            left, right = names, tags
        else:
            left, right = set(grams(paper_text)), set(grams(profile))
        baseline = lexical(profile, vocabulary)
        overlap = sorted(set(baseline) & set(query))
        result.update(
            keyword_basis="declared" if observed else "derived",
            keyword_matches=sorted(left & right),
            shared_terms=overlap[:20],
        )
        result["scores"] = {
            "A": len(left & right) / len(left | right) if left and right else None,
            "B": math.fsum(query[k] * baseline[k] for k in overlap) if baseline and query else None,
            "C": cosine(simple, profile_vector),
            "D": features["score"],
        }
    for method in METHODS:
        ordered = sorted(
            (r for r in output if r["scores"][method] is not None),
            key=lambda r: (-round(r["scores"][method], 8), -r["features"]["values"]["A"], r["id"]),
        )
        for index, item in enumerate(ordered, 1):
            item["ranks"][method] = index
    return output
