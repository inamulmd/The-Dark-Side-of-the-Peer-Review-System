"""Hand-check denominators, split isolation, allocation, safety and report replay."""

from math import log2
from types import SimpleNamespace

import metrics
import pytest
import run


def test_ranking_metrics():
    grades = {str(i): 0 for i in range(12)}
    grades.update({"1": 3, "6": 2})
    r = metrics.ranking(list(grades), set(grades), grades)
    assert r["P@3"] == 1 / 3 and r["P@5"] == 0.2
    assert r["R@5"] == 0.5 and r["R@10"] == 1
    assert r["MRR"] == 0.5
    assert r["nDCG@5"] == pytest.approx((7 / log2(3)) / (7 + 3 / log2(3)))


def test_missing_and_zero_are_distinct():
    ids = set("abcdef")
    r = metrics.ranking(["b"], ids, {"a": 3})
    assert r["P@5"] is r["R@5"] is r["MRR"] is None
    assert r["fill@5"] == 0.2
    grades = dict.fromkeys(ids, 0)
    r = metrics.ranking([], ids, grades)
    assert r["P@5"] == 0 and r["nDCG@5"] is r["MRR"] is None
    grades["a"] = 3
    r = metrics.ranking([], ids, grades)
    assert r["MRR"] == r["R@5"] == 0 and r["R@10"] is None
    for bad in [["x"], ["a", "a"]]:
        with pytest.raises(ValueError):
            metrics.ranking(bad, ids, grades)


def test_binary_and_domains():
    r = metrics.binary([(1, 0), (0, 1), (1, 1), (0, 0)])
    assert all(r[k] == 0.5 for k in ("precision", "recall", "f1", "fpr", "fnr"))
    assert metrics.binary([])["recall"] is None
    r = metrics.labels([{"A", "B"}, {"A"}], [{"B"}, set()], ["A", "B", "C"])
    assert r["supported"] == 2 and r["macro_f1"] == 0.5
    assert r["abstained"] == 1 and r["micro_f1"] == 0.5 and r["subset_accuracy"] == 0


def test_uncertainty_and_percentiles():
    assert metrics.paired({"a": [0, 1]})["low"] is None
    groups = {str(i): [i, i] for i in range(10)}
    a = metrics.paired(groups)
    assert a == metrics.paired(groups)
    assert a["low"] < a["delta"] == 4.5 < a["high"]
    assert metrics.timing(list(range(1, 31)))["p95_ms"] == 29
    assert metrics.timing([])["p50_ms"] is None


def test_ratings_and_guardrails():
    assert metrics.ratings([])["unsupported"] is None
    assert metrics.ratings([dict(support="uncited", usefulness=1, relevance=3)])["unsupported"] == 1
    with pytest.raises(ValueError):
        metrics.ratings([dict(support="supported", usefulness=0, relevance=4)])
    assert all(run.probes.guardrails().values())
    c = run.probes.conflicts()["metrics"]
    assert c["graph block"] == c["direct block"]
    assert c["graph alert"]["tp"] == c["direct alert"]["tp"] + 1


def panel(name, split, year):
    ids = [name + i for i in "abc"]
    return dict(
        id=name,
        split=split,
        cutoff=f"{year}-01-01",
        pool=[
            dict(id=i, interests="matching document", tags=["text"], capacity=1)
            for i in reversed(ids)
        ],
        cases=[
            dict(
                id=name + x,
                family=name + x,
                title=name + x,
                abstract="example",
                keywords=["text"],
                grades=dict.fromkeys(ids, 2),
                blocks={ids[2]: ["policy"]},
                confirmed=[ids[2]],
                conflicts_complete=True,
            )
            for x in "12"
        ],
    )


def test_replay_and_ties(monkeypatch):
    p = panel("dev", "validation", 2024)
    p["fit"] = [dict(interests="matching example", tags=["text"])]
    monkeypatch.setattr(run.ranking, "encoder", lambda: SimpleNamespace(text=lambda _: [1.0, 0.0]))
    result = run.ranking.run([p])
    assert all(r["order"] == ["deva", "devb"] for r in result["rows"])
    for r in result["allocation"]:
        assert r["filled"] == 2 and r["loads"] == {"deva": 1, "devb": 1, "devc": 0}
        assert r["overloaded"] == r["conflict_rate"] == 0
    for weights in result["weights"].values():
        assert sum(weights.values()) == pytest.approx(1)


def test_freeze_and_leakage(tmp_path, monkeypatch):
    store = tmp_path / "research/datasets/private"
    store.mkdir(parents=True)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    file = store / "data.json"
    snapshot = dict(
        purpose="independent",
        authorized=True,
        provenance="unit test only",
        fit=[dict(id="f", family="train", as_of="2022-01-01", interests="data", tags=[])],
        panels=[panel("one", "validation", 2023), panel("two", "test", 2024)],
    )
    run.report.save(file, snapshot)
    args = SimpleNamespace(snapshot=file, command="freeze")
    monkeypatch.setattr(run, "RESULTS", tmp_path / "results")
    run.run(args)
    args.command = "study"
    args.sha256 = run.sha(file)
    file.write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="SHA-256"):
        run.run(args)
    for key, val in (("family", "one1"), ("as_of", "2024-01-01"), ("id", "twoa")):
        bad = dict(snapshot, fit=[{**snapshot["fit"][0], key: val}])
        with pytest.raises(ValueError, match="leakage"):
            run.ranking.validate(bad, run.load(run.FIXTURE))
    snapshot["panels"][1]["cases"][0]["family"] = "one1"
    with pytest.raises(ValueError, match="family"):
        run.ranking.validate(snapshot, run.load(run.FIXTURE))


def test_report_cells(tmp_path):
    out = tmp_path / "table.csv"
    run.report.table(out, ["column"], [["=1+1"], [None]])
    assert "'=1+1" in out.read_text("utf8")
    assert "&lt;" in run.report.fmt("<value>")


def test_changed_output_detected(tmp_path):
    names = [
        "metrics.csv",
        "coverage.csv",
        "errors.csv",
        "predictions.json",
        "report.html",
        "split.json",
    ]
    for name in names:
        (tmp_path / name).write_text("{}", encoding="utf8")
    run.report.save(
        tmp_path / "manifest.json",
        dict(
            outputs={k: run.sha(tmp_path / k) for k in names},
            replay_digest=run.artifacts.digest({}),
        ),
    )
    assert run.verify(tmp_path) == run.artifacts.digest({})
    (tmp_path / "metrics.csv").write_text("edited", encoding="utf8")
    with pytest.raises(ValueError, match="Changed artifact"):
        run.verify(tmp_path)
