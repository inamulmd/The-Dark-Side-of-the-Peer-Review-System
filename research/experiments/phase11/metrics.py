"""Metric definitions shared by the CLI and hand-calculated tests."""

from math import ceil, log2
from random import Random
from statistics import fmean


def ratio(n, d):
    return n / d if d else None


def mean(values):
    known = [x for x in values if x is not None]
    return fmean(known) if known else None


def binary(pairs):
    pairs = list(pairs)
    tp, fp, fn, tn = [
        pairs.count(t) for t in [(True, True), (False, True), (True, False), (False, False)]
    ]
    if sum([tp, fp, fn, tn]) != len(pairs):
        raise ValueError("Expected binary pairs")
    return dict(
        n=len(pairs),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
        fpr=ratio(fp, fp + tn),
        fnr=ratio(fn, tp + fn),
    )


def ranking(order, eligible, grades):
    if len(set(order)) != len(order) or not set(order) <= eligible:
        raise ValueError("Duplicate or ineligible recommendation")
    result = {
        "fill@5": min(5, len(order)) / 5,
        "eligible": len(eligible),
        "judged": len(eligible & grades.keys()),
    }
    result.update(dict.fromkeys(("P@3", "P@5", "R@5", "R@10", "nDCG@5", "MRR")))
    if not eligible or not eligible <= grades.keys():
        return result
    values = [grades[x] for x in eligible]
    if any(type(g) is not int or not 0 <= g <= 3 for g in values):
        raise ValueError("Expected adjudicated grades from 0 to 3")
    ranked = [grades[x] for x in order]
    relevant = sum(g >= 2 for g in values)
    for k in (3, 5):
        if len(values) >= k:
            result[f"P@{k}"] = sum(g >= 2 for g in ranked[:k]) / k
    for k in (5, 10):
        if len(values) > k:
            result[f"R@{k}"] = ratio(sum(g >= 2 for g in ranked[:k]), relevant)

    def dcg(v):
        return sum((2**g - 1) / log2(i + 2) for i, g in enumerate(v[:5]))

    result["nDCG@5"] = ratio(dcg(ranked), dcg(sorted(values, reverse=True)))
    if relevant:
        result["MRR"] = next((1 / i for i, g in enumerate(ranked, 1) if g >= 2), 0.0)
    return result


def paired(groups):
    # Each group contributes one equally weighted mean difference.
    values = [fmean(group) for group in groups.values() if group]
    d = dict(panels=len(values), delta=mean(values), low=None, high=None)
    if len(values) >= 10:
        rng = Random(42)
        sims = sorted(fmean(rng.choices(values, k=len(values))) for _ in range(2000))
        d.update(low=sims[49], high=sims[1949])
    return d


def timing(samples):
    s = sorted(samples)
    return {
        "n": len(s),
        "mean_ms": mean(s),
        "p50_ms": s[ceil(len(s) * 0.5) - 1] if s else None,
        "p95_ms": s[ceil(len(s) * 0.95) - 1] if s else None,
        "max_ms": max(s, default=None),
    }


def labels(truth, predictions, classes):
    rows = {
        k: binary([(k in y, k in p) for y, p in zip(truth, predictions, strict=True)])
        for k in classes
    }
    supported = [r for r in rows.values() if r["tp"] + r["fn"]]
    micro = binary(
        [(k in y, k in p) for y, p in zip(truth, predictions, strict=True) for k in classes]
    )
    return dict(
        matrix=rows,
        subset_accuracy=mean(a == b for a, b in zip(truth, predictions, strict=True)),
        micro_f1=micro["f1"],
        macro_f1=mean(r["f1"] for r in supported),
        supported=len(supported),
        precision=micro["precision"],
        recall=micro["recall"],
        abstained=sum(not p for p in predictions),
    )


def ratings(observations):
    # Human annotations, never inferred from a citation match.
    for row in observations:
        if row["support"] not in ("supported", "contradicted", "unverifiable", "uncited") or any(
            type(row[k]) is not int or not 1 <= row[k] <= 5 for k in ("usefulness", "relevance")
        ):
            raise ValueError("Invalid human rating")
    return dict(
        support=mean(r["support"] == "supported" for r in observations),
        unsupported=mean(r["support"] != "supported" for r in observations),
        usefulness=mean(r["usefulness"] for r in observations),
        relevance=mean(r["relevance"] for r in observations),
    )
