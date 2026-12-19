"""Reproduce a local engineering run or evaluate a separately frozen private ranking panel."""
# ruff: noqa: E402  -- standalone repo entry point sets backend import paths first

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULTS = ROOT / "research/results"
sys.path.insert(0, str(ROOT / "backend"))

import bench
import probes
import ranking
import report
import review
from metrics import mean, ratings

from app.ai.embeddings import artifacts
from app.ai.recommendation import POLICY
from app.config import settings
from app.integrations import providers

FIXTURE = HERE.parent / "ranking/development.json"
REVIEW = RESULTS / "phase11-review.json"
JOBS = RESULTS / "phase11-jobs.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text("utf8"))


def private(path):
    if not path.resolve().is_relative_to((ROOT / "research/datasets/private").resolve()):
        raise ValueError("Keep independent inputs in research/datasets/private")
    return path


def checked(path, script):
    data = load(path)
    if data["source"] != artifacts.digest((HERE / script).read_text("utf8")):
        raise ValueError("Rerun changed measurement script: " + script)
    return data


def evaluate_review(rows, judgments):
    scores = {}
    if judgments is not None:
        if (
            judgments.get("review_sha256") != sha(REVIEW)
            or judgments.get("independent") is not True
        ):
            raise ValueError("Expected independent annotations tied to these outputs")
        scores = judgments["ratings"]
        if set(scores) != {r["topic"] + "/" + r["arm"] for r in rows if r["status"] == "shown"}:
            raise ValueError("Incomplete or unmatched ratings")
    summary = {}
    for arm in ["direct", "retrieval", "team"]:
        group = [r for r in rows if r["arm"] == arm]
        shown = [r for r in group if r["status"] == "shown"]
        labels = [scores[r["topic"] + "/" + arm] for r in shown] if scores else []
        summary[arm] = dict(
            n=len(group),
            shown=len(shown),
            target_in_context=mean(r["target_in_context"] for r in group),
            quote_accuracy=mean(r["quote_valid"] for r in shown),
            cited_target=mean(r["cited_target"] for r in shown),
            mean_ms=mean(r["elapsed_ms"] for r in group),
            mean_total_tokens=mean(r["tokens"] for r in group),
            api_usd=mean(r["api_usd"] for r in group),
            **ratings(labels),
        )
    return dict(rows=rows, metrics=summary, guards=probes.guardrails())


def config():
    src = [*HERE.glob("*.py"), *(ROOT / "backend/app").rglob("*.py")]
    return dict(
        git=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        source_sha256={p.relative_to(ROOT).as_posix(): sha(p) for p in sorted(src)},
        lock_sha256=sha(ROOT / "backend/uv.lock"),
        seed=42,
        platform=platform.platform(),
        python=platform.python_version(),
        encoder=artifacts.CONTRACT,
        threads=[2, 1],
        batch=settings().nlp_batch_size,
        generator=providers.CONTRACT,
        policy=POLICY,
        bootstrap=2000,
        minimum_panels=10,
    )


def verify(path):
    manifest = load(path / "manifest.json")
    required = {
        "metrics.csv",
        "coverage.csv",
        "errors.csv",
        "predictions.json",
        "report.html",
        "split.json",
    }
    if not required <= manifest["outputs"].keys():
        raise ValueError("Incomplete output list")
    for name, expected in manifest["outputs"].items():
        if Path(name).name != name or sha(path / name) != expected:
            raise ValueError("Changed artifact: " + name)
    data = load(path / "predictions.json")
    digest = artifacts.digest({k: v for k, v in data.items() if k not in ("bench", "review")})
    if digest != manifest["replay_digest"]:
        raise ValueError("Incorrect replay digest")
    return digest


def run(args):
    RESULTS.mkdir(parents=True, exist_ok=True)
    if args.command == "verify":
        digests = [verify(p) for p in args.directories]
        if len(set(digests)) != 1:
            raise ValueError("Deterministic predictions differ across runs")
        print("Verified", len(digests), "runs", digests[0])
        return
    if args.command == "review":
        report.save(
            REVIEW,
            dict(
                source=artifacts.digest((HERE / "review.py").read_text("utf8")),
                model=providers.FINGERPRINT,
                rows=review.run(),
            ),
        )
        print(REVIEW)
        return
    fixture = load(FIXTURE)
    if (
        artifacts.digest(fixture)
        != "1fded52904247b7167f8b93cb3f0d76d80d420a300e2168352bacb76cc2a5139"
    ):
        raise ValueError("Unexpected development fixture")
    if args.command in ("freeze", "study"):
        if not args.snapshot:
            raise ValueError("Required --snapshot")
        src = private(args.snapshot)
        raw = src.read_bytes()
        checksum = hashlib.sha256(raw).hexdigest()
        if args.command == "study" and args.sha256 != checksum:
            raise ValueError("Supply the frozen snapshot SHA-256")
        data = json.loads(raw)
        ranking.validate(data, fixture)
        if args.command == "freeze":
            print(checksum)
            return
        panels = [dict(p, fit=data["fit"]) for p in data["panels"] if p["split"] == args.split]
        scope = "Private ranking · " + args.split
        inputs = {"snapshot": checksum}
        result = {"ranking": ranking.run(panels)}
    else:
        panel = dict(fixture, id="engineering")
        scope = "Synthetic engineering checks"
        inputs = {"fixture": sha(FIXTURE)}
        panels = [panel]
        jobs = None
        if args.jobs:
            jobs = checked(JOBS, "jobs.py")["samples"]
            inputs["jobs"] = sha(JOBS)
        result = {}
        if args.bench:
            result["bench"] = bench.run(panel, jobs, args.api)
        result.update(
            ranking=ranking.run(panels),
            conflicts=probes.conflicts(),
            similarity=probes.similarity(),
            domains=probes.domains(),
        )
        if args.reviews:
            cache = checked(REVIEW, "review.py")
            if cache["model"] != providers.FINGERPRINT:
                raise ValueError("Run review again with this model")
            inputs["review"] = sha(REVIEW)
            if args.ratings:
                inputs["ratings"] = sha(private(args.ratings))
            result["review"] = evaluate_review(
                cache["rows"], load(args.ratings) if args.ratings else None
            )
        else:
            result["review"] = dict(metrics={}, guards=probes.guardrails())
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    out = RESULTS / ("phase11-" + run_id)
    out.mkdir()
    report.save(out / "predictions.json", result)
    report.save(out / "split.json", {p["id"]: [q["id"] for q in p["cases"]] for p in panels})
    report.render(result, out, scope, run_id)
    report.save(
        out / "inputs.json",
        dict(
            eligibility_policy=POLICY,
            study=inputs,
            synthetic_review_source=review.PASSAGES if args.command == "check" else None,
        ),
    )
    report.save(
        out / "manifest.json",
        dict(
            scope=scope,
            run_id=run_id,
            inputs=inputs,
            config=config(),
            replay_digest=artifacts.digest(
                {k: v for k, v in result.items() if k not in ("bench", "review")}
            ),
            outputs={p.name: sha(p) for p in out.iterdir()},
        ),
    )
    verify(out)
    print(out / "report.html")
    if "review" in result and not all(result["review"]["guards"].values()):
        raise RuntimeError("Evidence safeguard failed. Inspect report.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("verify").add_argument("directories", nargs="+", type=Path)
    commands.add_parser("review")
    for mode in ("freeze", "study"):
        p = commands.add_parser(mode)
        p.add_argument("--snapshot", type=Path, required=True)
        if mode == "study":
            p.add_argument("--sha256", required=True)
            p.add_argument("--split", choices=["validation", "test"], default="validation")
    probe = commands.add_parser("check")
    for key in ("bench", "api", "jobs", "reviews"):
        probe.add_argument("--" + key, action="store_true")
    probe.add_argument("--ratings", type=Path)
    args = parser.parse_args()
    if args.command == "check":
        if (args.jobs or args.api) and not args.bench:
            parser.error("--jobs and --api require --bench")
        if args.ratings and not args.reviews:
            parser.error("--ratings requires --reviews")
    run(args)


if __name__ == "__main__":
    main()
