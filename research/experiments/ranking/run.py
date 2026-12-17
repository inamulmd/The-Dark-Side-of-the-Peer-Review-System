"""Reproducible fixture-only comparison. Never opens an application database."""

import csv
import json
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))


def run():
    from app.ai.embeddings import artifacts, encoder
    from app.ai.recommendation import DEFAULT, METHODS, POLICY, score_pool

    source = json.loads(Path(__file__).with_name("development.json").read_text(encoding="utf-8"))
    if (
        artifacts.digest(source)
        != "1fded52904247b7167f8b93cb3f0d76d80d420a300e2168352bacb76cc2a5139"
    ):
        raise ValueError("Development fixture changed. Register a new version before comparing.")
    pool = [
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
            **r,
        }
        for r in source["pool"]
    ]
    out = ROOT / "research" / "results" / "ranking-development"
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source_sha256": artifacts.digest(source),
        "policy": POLICY,
        "encoder": artifacts.FINGERPRINT,
        "contract": artifacts.CONTRACT,
        "weights": DEFAULT,
        "k": 5,
        "purpose": source["purpose"],
        "judgments": 0,
        "relevance_metrics": None,
        "elapsed_seconds": {},
    }
    predictions = {}
    lines = []
    ablations = []
    for case in source["cases"]:
        key = case["id"]
        start = perf_counter()
        rows = score_pool(
            {**case, "cutoff": source["cutoff"]},
            pool,
            DEFAULT,
            encoder().text,
            training=source["fit"],
        )
        manifest["elapsed_seconds"][key] = perf_counter() - start
        predictions[key] = rows
        eligible = [r for r in rows if r["state"] == "eligible"]
        assert len(eligible) == 7 and all(not r["ranks"] for r in rows if r not in eligible)
        for method in METHODS:
            ranked = sorted(
                (r for r in eligible if method in r["ranks"]), key=lambda r: r["ranks"][method]
            )
            lines.append(
                [
                    key,
                    method,
                    len(eligible),
                    len(ranked),
                    len(ranked[:5]),
                    " ".join(r["id"] for r in ranked[:5]),
                ]
            )
        for drop, weight in DEFAULT.items():
            weights = {k: 0.0 if k == drop else v / (1 - weight) for k, v in DEFAULT.items()}
            variant = score_pool(
                {**case, "cutoff": source["cutoff"]},
                pool,
                weights,
                encoder().text,
                training=source["fit"],
            )
            assert [r["state"] for r in variant] == [r["state"] for r in rows]
            order = sorted((r for r in variant if "D" in r["ranks"]), key=lambda r: r["ranks"]["D"])
            ablations.append([key, drop, len(order), " ".join(r["id"] for r in order[:5])])
    with (out / "ablations.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["case", "dropped", "scorable", "first_five"])
        writer.writerows(ablations)
    manifest["prediction_sha256"] = artifacts.digest(predictions)
    for name, value in (("predictions", predictions), ("manifest", manifest)):
        (out / (name + ".json")).write_text(
            json.dumps(value, indent=2, allow_nan=False), encoding="utf-8"
        )
    with (out / "coverage.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["case", "method", "eligible", "scorable", "filled", "first_five"])
        writer.writerows(lines)
    print(manifest["source_sha256"], artifacts.digest(predictions))
    print((out / "coverage.csv").read_text(encoding="utf-8"))
    print("No independent judgments. Relevance metrics withheld.")


if __name__ == "__main__":
    run()
