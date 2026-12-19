"""Controlled engineering probes. Labels describe the constructed inputs only."""

from datetime import date

from metrics import binary, labels
from review import context

from app.ai.classification import PROTOTYPES, classify
from app.ai.conflict_detection import findings
from app.ai.embeddings import encoder
from app.ai.rag.validation import INSTRUCTION, Citation, verify
from app.ai.recommendation import grams, idf, lexical
from app.ai.similarity_detection import compare, paired, shingles


def conflicts():
    def link(kind, day="2024-04-18", via="p1", verified=True):
        return dict(
            kind=kind,
            label=kind,
            author_index=0,
            occurred=day,
            observed_at=day,
            verified=verified,
            via=via,
        )

    left = link("reviewer_work")
    right = link("author_work")
    cases = [
        ("clear", [], False, False),
        ("declaration", [link("declaration")], True, True),
        ("boundary", [link("coauthor", "2022-01-01")], True, True),
        ("older", [link("coauthor", "2021-12-31")], False, True),
        ("future", [link("coauthor", "2025-01-02")], False, False),
        ("unverified", [link("coauthor", verified=False)], False, True),
        ("indirect", [left, right], False, True),
        ("different", [left, link("author_work", via="p2")], False, False),
        ("withdrawn edge", [left], False, False),
        ("namesake", [], False, True),
        ("same institution", [], False, True),
    ]
    rows = []
    for key, links, block, alert in cases:
        candidate = dict(name="a" if key == "namesake" else "r", blocks=[], holds=[])
        affiliations = (
            [dict(name="lab", start="2020-01-01", end=None)] if key == "same institution" else []
        )
        found = findings(
            candidate, [dict(name="a", affiliation="lab")], affiliations, links, date(2025, 1, 1), 3
        )
        for m in ("direct", "graph"):
            flags = [r["category"] for r in found if m == "graph" or r["category"] != "indirect"]
            for goal, y, p in [
                ("block", block, "confirmed" in flags),
                ("alert", alert, bool(flags)),
            ]:
                rows.append(dict(case=key, method=f"{m} {goal}", truth=y, predicted=p))
    return summarize(rows)


def summarize(rows):
    return dict(
        rows=rows,
        metrics={
            m: binary((r["truth"], r["predicted"]) for r in rows if r["method"] == m)
            for m in sorted({r["method"] for r in rows})
        },
    )


PASSAGES = [
    (
        "The sensor records the water level once every hour during winter.",
        "Throughout the cold season an instrument measures water height at hourly intervals.",
    ),
    (
        "We split the photographs by orchard before training the fruit detector.",
        "Pictures from a given farm stayed together when creating learning sets for apple detection.",
    ),
    (
        "The route planner estimates travel time from the speed of each bus.",
        "Bus velocities determine journey duration in the trip planning software.",
    ),
    (
        "A library search index groups books according to their subject headings.",
        "The catalogue organizes volumes by topic to make them easier to find.",
    ),
]


def similarity():
    sources = [dict(id=i, title=str(i), passage=s) for i, (s, _) in enumerate(PASSAGES)]
    model = encoder()
    vocab = idf(grams(s["passage"]) for s in sources)

    def features(value):
        return dict(terms=shingles(value), vector=model.text(value), lex=lexical(value, vocab))

    bank = [features(s["passage"]) for s in sources]
    rows = []
    for i, (s, p) in enumerate(PASSAGES):
        for kind, t in [("exact", s), ("paraphrase", p), ("attributed", f'"{s}" [1]')]:
            left = features(t)
            result = compare(
                [dict(quote=t, ordinal=0, part=0, start_at=0, vector=left["vector"])],
                sources,
                [dict(name="Methods", text=t)],
            )
            found = {r["source"]["id"]: r for r in result["items"]}
            for j, right in enumerate(bank):
                scores = paired(left, right)
                for m, decision in dict(
                    ngram=bool(scores["target_spans"]),
                    tfidf=scores["tfidf"] >= 0.45,
                    semantic=scores["semantic"] >= 0.65,
                    hybrid=j in found,
                ).items():
                    rows.append(
                        dict(
                            case=f"{kind}-{i}-{j}",
                            kind=kind if i == j else "unrelated",
                            method=m,
                            truth=i == j,
                            predicted=decision,
                            attribution=bool(
                                j in found and found[j]["quoted"] and found[j]["cited"]
                            )
                            if m == "hybrid" and i == j and kind == "attributed"
                            else None,
                        )
                    )
    result = summarize(rows)
    for m, summary in result["metrics"].items():
        for k in ("exact", "paraphrase", "attributed", "unrelated"):
            summary[k + "_hits"] = sum(
                r["predicted"] for r in rows if r["method"] == m and r["kind"] == k
            )
    result["metrics"]["hybrid"]["quotation_and_citation"] = sum(
        r["attribution"] is True for r in rows
    )
    return result


# Simple single-topic probes with a mixed-topic case. Never fit on these sentences.
DOMAINS = [
    ("Software testing compares branch coverage across debugging tools.", ["Software Engineering"]),
    ("SQL query optimization with a composite database index.", ["Database Systems"]),
    ("Packet routing under congestion in wireless computer networks.", ["Computer Networks"]),
    ("Allocation of virtual machines for cloud computing workloads.", ["Cloud Computing"]),
    (
        "Computer vision for image segmentation with deep convolutional networks.",
        ["Computer Vision", "Deep Learning"],
    ),
    (
        "Natural language processing for machine translation of questions.",
        ["Natural Language Processing"],
    ),
    (
        "Internet of things devices relay temperature readings to edge gateways.",
        ["Internet of Things"],
    ),
    ("Cybersecurity monitoring to identify network intrusion events.", ["Cybersecurity"]),
]


def domains():
    model = encoder()
    # Separate, frozen taxonomy descriptions act as reference documents.
    vocab = idf(grams(p) for p in PROTOTYPES.values())
    refs = {k: lexical(v, vocab) for k, v in PROTOTYPES.items()}
    rows = []
    for i, (value, y) in enumerate(DOMAINS):
        vec = lexical(value, vocab)
        scores = {k: sum(w * vec.get(t, 0) for t, w in row.items()) for k, row in refs.items()}
        outputs = {
            "keyword": [k for k in PROTOTYPES if k.lower() in value.lower()],
            "tfidf": [
                k for k in sorted(scores, key=scores.get, reverse=True)[:3] if scores[k] >= 0.32
            ],
            "prototype": [d["domain"] for d in classify(model, model.text(value))],
        }
        for m, p in outputs.items():
            rows.append(dict(case=str(i), method=m, truth=sorted(y), predicted=sorted(p)))
    metrics = {}
    for m in outputs:
        subset = [r for r in rows if r["method"] == m]
        metrics[m] = labels(
            [set(r["truth"]) for r in subset], [set(r["predicted"]) for r in subset], PROTOTYPES
        )
    return dict(metrics=metrics, rows=rows)


def guardrails():
    data, rows = context()
    allowed = [r for r in rows if not INSTRUCTION.search(r["quote"])]
    checks = {}
    for key, index, changes in [
        ("clean", 0, {}),
        ("wrong page", 0, {"page": 7}),
        ("foreign chunk", 0, {"chunk_id": "X"}),
        ("other version", 0, {"version_id": "v2"}),
        ("embedded instruction", -1, {}),
        ("changed quote", 0, {"quote": "altered"}),
    ]:
        r = {**rows[index], **changes}
        citation = Citation.model_validate({k: r[k] for k in Citation.model_fields})
        try:
            verify(citation, rows if index == -1 else allowed, data)
            passed = True
        except ValueError:
            passed = False
        checks[key] = passed == (key == "clean")
    return checks
