"""Static ranking and two-seat, capacity-constrained allocation replay."""

from collections import defaultdict
from datetime import date
from functools import lru_cache
from statistics import pstdev

from metrics import mean, paired, ranking, ratio

from app.ai.embeddings import encoder
from app.ai.recommendation import DEFAULT, METHODS, canonical, score_pool

METRICS = ["fill@5", "P@3", "P@5", "R@5", "R@10", "nDCG@5", "MRR"]


def variants():
    result = {"D": DEFAULT}
    for feature, initial in DEFAULT.items():
        for label, value in [("drop", 0), ("-0.05", initial - 0.05), ("+0.05", initial + 0.05)]:
            result[f"D {feature} {label}"] = {
                k: value if k == feature else v * (1 - value) / (1 - initial)
                for k, v in DEFAULT.items()
            }
    result["D content only"] = {k: v / 0.8 if k in "SEP" else 0.0 for k, v in DEFAULT.items()}
    return result


def validate(snapshot, fixture):
    if (
        snapshot["purpose"] != "independent"
        or snapshot.get("authorized") is not True
        or not snapshot.get("provenance")
    ):
        raise ValueError("Require authorization and independent label provenance")
    family_split = {}
    titles = {canonical(q["title"]) for q in fixture["cases"]}
    train = {canonical(r["interests"]) for r in fixture["fit"]}
    ids = set()
    reviewers = set()
    periods = defaultdict(list)
    for panel in snapshot["panels"]:
        split = panel["split"]
        when = date.fromisoformat(panel["cutoff"])
        periods[split].append(when)
        if split not in ("validation", "test") or not panel["pool"] or not panel["cases"]:
            raise ValueError("Invalid evaluation panel")
        for r in panel["pool"]:
            numeric = ("capacity", "assigned", "reserved", "completed", "on_time", "overdue")
            if any(type(r.get(k, 0)) is not int or r.get(k, 0) < 0 for k in numeric) or r.get(
                "on_time", 0
            ) > r.get("completed", 0):
                raise ValueError("Invalid capacity or history")
            if (
                type(r.get("available", True)) is not bool
                or not isinstance(r["interests"], str)
                or not isinstance(r["tags"], list)
            ):
                raise ValueError("Invalid reviewer fields")
        candidates = {c["id"] for c in panel["pool"]}
        if candidates & reviewers or len(candidates) != len(panel["pool"]):
            raise ValueError("Pool overlapping panels into one independent unit")
        reviewers.update(candidates)
        for q in panel["cases"]:
            if not isinstance(q["keywords"], list) or not isinstance(q["abstract"], str):
                raise ValueError("Missing paper fields")
            title = canonical(q["title"])
            if (
                not title
                or title in titles
                or q["id"] in ids
                or not q["family"]
                or family_split.setdefault(q["family"], panel["id"]) != panel["id"]
            ):
                raise ValueError("Duplicate case, fixture or family crosses panels")
            ids.add(q["id"])
            titles.add(title)
            if not q["grades"].keys() <= candidates or any(
                type(g) is not int or g not in range(4) for g in q["grades"].values()
            ):
                raise ValueError("Invalid independent grades")
            if not set(q["confirmed"]) <= candidates or type(q["conflicts_complete"]) is not bool:
                raise ValueError("Conflict labels must refer to this panel")
            if not (q.get("blocks", {}).keys() | q.get("holds", {}).keys()) <= candidates:
                raise ValueError("Unknown eligibility key")
    if (
        not periods["validation"]
        or not periods["test"]
        or not snapshot["fit"]
        or max(periods["validation"]) >= min(periods["test"])
    ):
        raise ValueError("Require chronological train, validation and test")
    if len({p["id"] for p in snapshot["panels"]}) != len(snapshot["panels"]):
        raise ValueError("Duplicate panel")
    for f in snapshot["fit"]:
        if (
            f["family"] in family_split
            or f["id"] in reviewers
            or canonical(f["interests"]) in train
            or date.fromisoformat(f["as_of"]) >= min(periods["validation"])
        ):
            raise ValueError("Training leakage")


def pool(panel):
    return [
        dict(
            {
                "name": r["id"],
                "available": True,
                "capacity": 2,
                "assigned": 0,
                "reserved": 0,
                "completed": 0,
                "on_time": 0,
                "overdue": 0,
                "domains": [],
                "works": [],
            },
            **r,
        )
        for r in panel["pool"]
    ]


def score(panel, q, profiles, weights, embed, loads=None):
    batch = []
    for row in profiles:
        r = row.copy()
        r["assigned"] += (loads or {}).get(r["id"], 0)
        for key in ("blocks", "holds"):
            r[key] = [*r.get(key, []), *q.get(key, {}).get(r["id"], [])]
        batch.append(r)
    return score_pool(
        {**q, "cutoff": panel["cutoff"]}, batch, weights, embed, training=panel["fit"]
    )


def order(rows, method):
    return [
        r["id"]
        for r in sorted(rows, key=lambda r: r["ranks"].get(method, float("inf")))
        if method in r["ranks"]
    ]


def replay(panel, profiles, method, embed, weights=DEFAULT):
    loads = {p["id"]: 0 for p in profiles}
    assignments = {}
    violations = known = 0
    for q in panel["cases"]:
        chosen = []
        for _ in range(2):
            rows = score(panel, q, profiles, weights, embed, loads)
            pick = next((i for i in order(rows, method[0]) if i not in chosen), None)
            if pick is None:
                break
            if q.get("conflicts_complete"):
                known += 1
                violations += pick in q["confirmed"]
            chosen.append(pick)
            loads[pick] += 1
        assignments[q["id"]] = chosen
    use = [
        (p["assigned"] + p["reserved"] + loads[p["id"]]) / p["capacity"]
        for p in profiles
        if p["available"] and p["capacity"] > 0
    ]
    return dict(
        assignments=assignments,
        loads=loads,
        filled=sum(loads.values()),
        slots=2 * len(assignments),
        quorum=sum(len(a) == 2 for a in assignments.values()),
        utilization=mean(use),
        sd=pstdev(use) if use else None,
        maximum=max(use, default=None),
        overloaded=sum(v > 1 for v in use),
        violations=violations,
        known=known,
        conflict_rate=ratio(violations, known),
    )


def run(panels):
    embed = lru_cache(maxsize=2048)(encoder().text)
    records = []
    allocation = []
    eligibility = []
    contrasts = defaultdict(list)
    weights = variants()
    for panel in panels:
        profiles = pool(panel)
        for q in panel["cases"]:
            judgments = q.get("grades", {})
            base = score(panel, q, profiles, DEFAULT, embed)
            eligible = {r["id"] for r in base if r["state"] == "eligible"}
            eligibility.extend(
                dict(
                    panel=panel["id"],
                    case=q["id"],
                    id=r["id"],
                    state=r["state"],
                    reasons=r["reasons"],
                )
                for r in base
            )
            results = {}
            for name in ["A", "B", "C", *weights]:
                rows = base if name in METHODS else score(panel, q, profiles, weights[name], embed)
                if eligible != {r["id"] for r in rows if r["state"] == "eligible"}:
                    raise ValueError("Ablation changed eligibility")
                ranked = order(rows, name[0])
                scores = ranking(ranked, eligible, judgments)
                records.append(
                    dict(
                        panel=panel["id"],
                        case=q["id"],
                        method=name,
                        order=ranked,
                        unchanged=ranked[:5] == order(base, "D")[:5],
                        **scores,
                    )
                )
                results[name] = scores["nDCG@5"]
            if results["D"] is not None and results["C"] is not None:
                contrasts[panel["id"]].append(results["D"] - results["C"])
        for m in ["A", "B", "C", *weights]:
            allocation.append(
                dict(
                    panel=panel["id"],
                    method=m,
                    **replay(panel, profiles, m, embed, weights.get(m, DEFAULT)),
                )
            )
    summary = {}
    for name in ["A", "B", "C", *weights]:
        rows = [r for r in records if r["method"] == name]
        summary[name] = {k: mean(r[k] for r in rows) for k in METRICS}
        summary[name]["n"] = len(rows)
        summary[name]["same_top5_as_D"] = mean(r["unchanged"] for r in rows)
        usage = [r for r in allocation if r["method"] == name]
        summary[name].update(
            slots_filled=sum(r["filled"] for r in usage),
            load_sd=mean(r["sd"] for r in usage),
            overloads=sum(r["overloaded"] for r in usage),
            conflict_rate=ratio(
                sum(r["violations"] for r in usage), sum(r["known"] for r in usage)
            ),
        )
        summary[name]["denominators"] = {k: sum(r[k] is not None for r in rows) for k in METRICS}
    return dict(
        metrics=summary,
        rows=records,
        allocation=allocation,
        eligibility=eligibility,
        paired_D_minus_C=paired(contrasts),
        weights=weights,
    )
