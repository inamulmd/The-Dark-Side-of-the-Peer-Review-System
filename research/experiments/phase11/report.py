"""Build portable tables and a self-contained, script-free evaluation dashboard."""

import csv
import json
from html import escape

TITLES = {
    "ranking": "Reviewer ranking",
    "conflicts": "Conflict screening",
    "similarity": "Passage matching",
    "review": "Review assistance",
    "domains": "Domain suggestions",
    "bench": "Performance",
}
NOTES = {
    "ranking": "A = keywords, B = TF-IDF, C = MiniLM, D = hybrid. Fill@5 counts occupied places. Load SD includes available reviewers with zero load. Ranking quality needs independent grades and conflict rates need complete conflict labels.",
    "conflicts": "Constructed cases only. An alert calls for inspection. A shared collaborator does not establish a conflict.",
    "similarity": "Each channel sees the same pairs. The three positive types each have four pairs, plus 36 unrelated comparisons. Quoted words count as matches even with attribution. Overlap cannot establish misconduct.",
    "review": "One synthetic document, two questions. The target is the section written for each question. Exact citation checks do not determine scientific support. The team can use an additional verifier call. Times include local model startup.",
    "domains": "Eight constructed inputs. Precision and recall use pooled label decisions. Macro F1 averages labels with positive support. Exact set accuracy requires every label to match.",
    "bench": "Times in milliseconds. Nearest-rank percentiles include successes only. The API test uses fresh connections to the local health endpoint. Small samples describe these runs only.",
}
BARS = {
    "ranking": "fill@5",
    "conflicts": "recall",
    "similarity": "f1",
    "review": "target_in_context",
    "domains": "macro_f1",
    "bench": "p50_ms",
}


def save(path, value):
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False) + "\n", encoding="utf8"
    )


def table(path, columns, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for row in rows:
            writer.writerow(
                [
                    "'" + v
                    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                    for v in row
                ]
            )


def fmt(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return escape(str(v))


def render(result, out, scope, run_id):
    metrics = []
    issues = []
    bars = []
    for name in TITLES:
        if name not in result:
            continue
        group = result[name]
        parts = []
        for method, values in group["metrics"].items():
            for key, value in values.items():
                if not isinstance(value, (dict, list)):
                    metrics.append([name, method, key, value])
        cols = list(dict.fromkeys(k for g, m, k, v in metrics if g == name and v is not None))
        if name == "bench":
            cols = ["n", "p50_ms", "p95_ms", "max_ms", "mean_ms", "errors", "success_per_second"]
        header = "".join(f"<th>{escape(k.replace('_', ' '))}</th>" for k in cols)
        for method, values in group["metrics"].items():
            cells = "".join(f"<td>{fmt(values.get(k))}</td>" for k in cols)
            parts.append(f"<tr><th>{escape(method)}</th>{cells}</tr>")
        metric = BARS[name]
        series = [(m, d[metric]) for m, d in group["metrics"].items() if d.get(metric) is not None]
        high = max([1] + [v for m, v in series])
        chart = "".join(
            f'<div class="row"><span>{escape(m)}</span><meter min="0" max="{high}" value="{v}"></meter><b>{fmt(v)}</b></div>'
            for m, v in series
            if name != "ranking" or len(m) == 1
        )
        extra = ""
        if name == "ranking":
            extra = (
                "<p>Paired nDCG@5 difference, D minus C · "
                + fmt(group["paired_D_minus_C"]["delta"])
                + "</p>"
            )
            paired = group["paired_D_minus_C"]
            if paired["low"] is not None:
                extra += f"<p>95% panel bootstrap interval · {fmt(paired['low'])} to {fmt(paired['high'])} across {paired['panels']} panels.</p>"
            if not paired["panels"]:
                extra = "<p><b>Relevance withheld.</b> No panel has complete positive judgments for this contrast.</p>"
        if name == "bench":
            extra = f"<p>Peak runner memory · {group['peak_runner_mib']:.1f} MiB. Excludes child processes and services.</p>"
        if name == "review":
            extra = (
                "<p>Evidence safeguards · "
                + str(sum(group["guards"].values()))
                + " of "
                + str(len(group["guards"]))
                + " checks passed</p>"
            )
            for k, v in group["guards"].items():
                if not v:
                    issues.append([name, "guard", k, "expected behavior failed"])
        if not parts:
            bars.append(
                f'<section id="{name}"><h2>{TITLES[name]}</h2>{extra}<p>Generation was not requested for this run.</p></section>'
            )
            continue
        bars.append(
            f'<section id="{name}"><h2>{TITLES[name]}</h2><p>{NOTES[name]}</p>{extra}<h3>{escape(metric.replace("_", " "))}</h3>{chart}<details open><summary>Measured values</summary><div class="scroll"><table><thead><tr><th>Method</th>{header}</tr></thead><tbody>{"".join(parts)}</tbody></table></div></details></section>'
        )
        for r in group.get("rows", []):
            if "truth" in r and r["truth"] != r["predicted"]:
                issues.append(
                    [
                        name,
                        r["method"],
                        r["case"],
                        f"Expected {r['truth']}, observed {r['predicted']}",
                    ]
                )
            if name == "review":
                if r["status"] != "shown" or not r.get("cited_target"):
                    issues.append(
                        [name, r["arm"], r["topic"], r["status"] + " · target citation unconfirmed"]
                    )
            if name == "ranking" and r["fill@5"] < 1:
                issues.append([name, r["method"], r["case"], "unfilled top five"])
    for key, data in result.get("bench", {}).get("metrics", {}).items():
        if data.get("errors") or data.get("warmup_errors"):
            issues.append(["bench", key, "HTTP", "health check failed"])
    table(out / "metrics.csv", ["experiment", "method", "metric", "value"], metrics)
    table(out / "errors.csv", ["experiment", "method", "case", "finding"], issues)
    rank = result.get("ranking", {})
    table(
        out / "denominators.csv",
        ["method", "metric", "papers"],
        [
            [m, k, n]
            for m, values in rank.get("metrics", {}).items()
            for k, n in values["denominators"].items()
        ],
    )
    table(
        out / "coverage.csv",
        ["panel", "case", "method", "eligible", "judged", "ordered_ids"],
        [
            [r["panel"], r["case"], r["method"], r["eligible"], r["judged"], " ".join(r["order"])]
            for r in rank.get("rows", [])
        ],
    )
    table(
        out / "workload.csv",
        ["panel", "method", "reviewer", "added"],
        [
            [r["panel"], r["method"], k, v]
            for r in rank.get("allocation", [])
            for k, v in r["loads"].items()
        ],
    )
    table(
        out / "confusion.csv",
        ["method", "domain", "tp", "fp", "fn", "tn"],
        [
            [m, k, d["tp"], d["fp"], d["fn"], d["tn"]]
            for m, values in result.get("domains", {}).get("metrics", {}).items()
            for k, d in values["matrix"].items()
        ],
    )
    table(
        out / "eligibility.csv",
        ["panel", "case", "candidate", "state", "reasons"],
        [
            [r["panel"], r["case"], r["id"], r["state"], " ".join(r["reasons"])]
            for r in rank.get("eligibility", [])
        ],
    )
    nav = "".join(f'<a href="#{k}">{TITLES[k]}</a>' for k in TITLES if k in result)
    findings = "".join(
        "<li>" + escape(" · ".join(map(str, issue))) + "</li>" for issue in issues[:30]
    )
    html = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PeerLens · Evaluation</title><style>
body{margin:0 auto;max-width:1130px;background:#f2f6fb;padding:28px 4vw;color:#122541;font:16px/1.55 system-ui}
header{background:#132444;color:white;padding:30px;border-radius:18px}h1,h2{margin:0 0 .4em;line-height:1.2}h1{font-size:clamp(26px,4vw,40px)}header p{color:#cadbf4}header{overflow-wrap:anywhere}nav{display:flex;flex-wrap:wrap;gap:6px}summary{padding:6px 0}section{scroll-margin-top:14px}
section{margin:18px 0;padding:clamp(16px,3vw,30px);border-radius:16px;background:white;border:1px solid #dbe3ef}h3{color:#28568a;font-size:14px;text-transform:uppercase;letter-spacing:1px}
a{color:#a7eee7;margin-right:15px}summary{cursor:pointer;font-weight:600;color:#3359a3;margin:16px 0}
.row{display:grid;grid-template-columns:minmax(100px,30%) 1fr 80px;gap:12px;align-items:center;font-size:14px;overflow-wrap:anywhere}.row b{text-align:right}
meter{width:100%;height:24px}meter::-webkit-meter-optimum-value{background:#087c79}.scroll{overflow:auto}
table{border-collapse:separate;border-spacing:0;font-size:14px;font-variant-numeric:tabular-nums;min-width:100%}td,th{padding:9px;text-align:right;border-bottom:1px solid #e6eef7;white-space:nowrap}th:first-child{text-align:left;position:sticky;left:0;background:white}thead th,thead th:first-child{background:#eef3fa}li{margin-bottom:8px;overflow-wrap:anywhere}
</style>"""
    html += f"<header>PEERLENS AI · PHASE 11<h1>{escape(scope)}</h1><p>{escape(run_id)} · Unavailable measures appear as dashes or are omitted. See the CSV files for all denominators.</p><nav>{nav}</nav></header>"
    if "review" in result and "ranking" in result:
        reviews = result["review"]["metrics"]
        guard = result["review"]["guards"]
        cases = result["ranking"]["metrics"]["D"]["n"]
        shown = sum(r["shown"] for r in reviews.values())
        total = sum(r["n"] for r in reviews.values())
        html += f"<section><h2>Run summary</h2><p>{cases} ranking cases · {sum(guard.values())} of {len(guard)} evidence safeguards passed</p>"
        if total:
            html += f"<p>{shown} of {total} generated responses passed the display checks. Human support and usefulness require independent ratings.</p>"
        hybrid = result["similarity"]["metrics"]["hybrid"]
        matches = hybrid["tp"] + hybrid["fn"]
        screening = result["conflicts"]["metrics"]
        hybrid_ranking = result["ranking"]["metrics"]["D"]
        html += f"""<ul>
        <li>The hybrid ranker filled {hybrid_ranking["slots_filled"]} of {cases * 2} seats with {hybrid_ranking["overloads"]} reviewers over capacity. Independent expertise grades are unavailable.</li>
        <li>Direct checks found {screening["direct alert"]["tp"]} alerts. Checking relationship paths found {screening["graph alert"]["tp"]}.</li>
        <li>The hybrid matcher found {hybrid["tp"]} of {matches} related pairs. It missed {hybrid["fn"]} and flagged {hybrid["fp"]} unrelated pairs.</li>
        </ul>"""
        if total:
            html += "<details><summary>Which answers cited the target section?</summary><ul>"
            for r in result["review"]["rows"]:
                verdict = (
                    "Target cited"
                    if r.get("cited_target")
                    else "Different passage"
                    if r["status"] == "shown"
                    else r["status"]
                )
                html += f"<li>{fmt(r['topic'].capitalize())} / {fmt(r['arm'])} &middot; {fmt(verdict)}</li>"
            html += "</ul></details>"
        html += "<p>These constructed examples check software behavior. They cannot establish accuracy on real submissions.</p></section>"
    html += (
        "".join(bars)
        + f"<section><h2>Cases to inspect · {len(issues)}</h2><p>First 30 entries from errors.csv. A withheld suggestion can be the correct outcome.</p><ul>{findings}</ul></section></html>"
    )
    (out / "report.html").write_text(html, encoding="utf8")
