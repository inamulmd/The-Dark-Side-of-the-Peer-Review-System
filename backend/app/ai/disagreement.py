"""Within-paper descriptive comparisons of complete, independent score vectors."""

import re
from itertools import combinations
from statistics import mean, median, stdev

from app.ai.embeddings import artifacts, encoder
from app.ai.rag import Data


def concordance(matrix: list[list[int]]) -> float | None:
    # Kendall W with average ranks and a correction for each group of tied criteria.
    m = len(matrix)
    if m < 2 or any(len(row) != 7 or len(set(row)) < 2 for row in matrix):
        return None
    n = 7
    totals = [0.0] * n
    ties = 0
    for row in matrix:
        ties += sum(row.count(x) ** 3 - row.count(x) for x in set(row))
        for i, x in enumerate(row):
            totals[i] += sum(v < x for v in row) + (row.count(x) + 1) / 2
    spread = sum((r - m * (n + 1) / 2) ** 2 for r in totals)
    return round(12 * spread / (m * m * (n**3 - n) - m * ties), 3)


def vectors(values: list[str]) -> list[list[float]]:
    if not values:
        return []
    try:
        model = encoder()
        return model.encode([next(model.windows(s[:1600])) for s in values])
    except (artifacts.Unavailable, ValueError, StopIteration):
        return []


def cosine(a: list[float], b: list[float]) -> float:
    return max(-1.0, min(1.0, round(sum(x * y for x, y in zip(a, b, strict=True)), 3)))


OPINION = re.compile(
    r"\b(methods?|methodology|design|evaluation|results?|analysis|writing|explanation|evidence|baselines?)\s+(?:is|are|was|were)\s+(not )?(clear|unclear|sound|valid|invalid|adequate|inadequate|strong|weak|convincing|unconvincing)\b",
    re.I,
)


def observations(summary: str) -> dict[str, dict[bool, str]]:
    """Keep short literal clauses. Suppress mixed opinions about the same subject."""
    result: dict[str, dict[bool, str]] = {}
    for m in OPINION.finditer(summary):
        positive = m[3].lower() in {"clear", "sound", "valid", "adequate", "strong", "convincing"}
        result.setdefault(
            m[1].lower().removesuffix("s") if m[1].lower() != "analysis" else "analysis", {}
        )[positive != bool(m[2])] = m[0]
    return result


def contrasts(left: str, right: str) -> list[list[str]]:
    a, b = observations(left), observations(right)
    return [
        [a[k][p], b[k][not p]]
        for k in a
        if k in b and len(a[k]) == len(b[k]) == 1
        for p in a[k]
        if p not in b[k]
    ]


def compare(reviews: list[Data]) -> Data:
    items = []
    pairs = []
    n = len(reviews)
    keys = sorted(reviews[0]["scores"]) if n else []
    matrix = [[r["scores"][k] for k in keys] for r in reviews]
    for i, key in enumerate(keys):
        scores = [row[i] for row in matrix]
        difference = max(scores) - min(scores)
        items.append(
            dict(
                key=key,
                scores=scores,
                mean=round(mean(scores), 2),
                median=median(scores),
                sd=round(stdev(scores), 2) if n > 1 else None,
                spread=difference,
                attention=difference >= 2,
            )
        )
    # The full score matrix is cheap. Bound summary comparisons independently.
    sample = reviews[:10] if n >= 2 else []
    embeds = vectors([r["summary"] for r in sample])
    for a, b in combinations(range(len(sample)), 2):
        left, right = sample[a], sample[b]
        opposed = {left["recommendation"], right["recommendation"]} == {"accept", "reject"}
        gaps = [k for k in keys if abs(left["scores"][k] - right["scores"][k]) >= 2]
        pairs.append(
            dict(
                left=a + 1,
                right=b + 1,
                opposed=opposed,
                contrasts=contrasts(left["summary"], right["summary"]),
                gaps=gaps,
                similarity=cosine(embeds[a], embeds[b]) if embeds else None,
            )
        )
    return dict(
        count=n,
        criteria=items,
        pairs=pairs,
        concordance=concordance(matrix),
        reviewers=[
            {"recommendation": r["recommendation"], "summary": r["summary"]} for r in reviews
        ],
        attention=any(i["attention"] for i in items)
        or {"accept", "reject"}.issubset({r["recommendation"] for r in reviews}),
    )
