"""Uncalibrated domain suggestions, sourced phrases and local representation builders."""

import math
import re
from collections import Counter
from functools import lru_cache
from typing import Any

from app.ai.embeddings import Encoder, encoder
from app.ai.embeddings.artifacts import digest
from app.ai.preprocessing import Passage, normalize, split
from app.config import settings

PROTOTYPES = {
    "Artificial Intelligence": "artificial intelligence, automated reasoning, planning, intelligent agents, knowledge representation",
    "Machine Learning": "machine learning, training classification models, regression, supervised learning, prediction, feature selection",
    "Deep Learning": "deep learning, neural networks, backpropagation, transformer architectures, convolutional networks",
    "Computer Vision": "computer vision, image processing, object detection, image segmentation, video recognition",
    "Natural Language Processing": "natural language processing, NLP, language models, machine translation, text classification, tokenization",
    "Data Science": "data science, statistical analysis, data mining, visualization, exploratory analytics",
    "Cloud Computing": "cloud computing, serverless services, virtual machines, distributed infrastructure, resource allocation",
    "Cybersecurity": "cybersecurity, intrusion detection, network security, threat monitoring, data protection",
    "Software Engineering": "software engineering, code quality, software testing, debugging, requirements, maintenance",
    "Internet of Things": "internet of things, IoT, smart devices, wireless sensors, edge computing",
    "Computer Networks": "computer networks, packet routing, internet protocols, congestion control, wireless communication",
    "Database Systems": "database systems, SQL query optimization, database indexes, transaction isolation, relational databases",
}
STOP = set(
    "a an the and or but nor for in at of with by from to on is were was are be been being as can we our these this those that than has have had it its their they which who when between where using used use results study paper method proposed also some such may into how more show based other through these both".split()
)
TERM = re.compile(r"[^\W\d_][\w+#-]*", re.UNICODE)
CUES = {
    "Problem": r"\b(?:challenge|problem|gap|aim|objective|investigate)\b",
    "Contribution": r"\b(?:we (?:propose|present|introduce|develop)|contributions?)\b",
    "Method": r"\b(?:algorithm|approach|model|method|training|experiment)\b",
    "Dataset": r"\b(?:datasets?|corpus|benchmark|data set)\b",
    "Limitation": r"\b(?:limitations?|limited|future work|drawback)\b",
}
THRESHOLD = 0.32


def pipeline() -> str:
    return digest(
        {
            "method": "section-tfidf-prototype-v1",
            "domains": PROTOTYPES,
            "cues": CUES,
            "threshold": THRESHOLD,
            "max_chunks": settings().nlp_max_chunks,
            "batch_size": settings().nlp_batch_size,
            "stop": sorted(STOP),
        }
    )


def keywords(chunks: list[Passage]) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    documents: Counter[str] = Counter()
    example: dict[str, dict[str, Any]] = {}
    for index, chunk in enumerate(chunks):
        seen = set()
        previous = None
        for word in TERM.finditer(chunk.text):
            term = word[0].casefold().strip("-")
            if term in STOP or len(term) < 2:
                previous = None
                continue
            starts = [word.start()]
            if previous and chunk.text[previous.end() : word.start()].isspace():
                starts.append(previous.start())
            for start in starts:
                phrase = chunk.text[start : word.end()]
                key = phrase.casefold()
                if len(key) > 80:
                    continue
                seen.add(key)
                counts[key] += 1
                if key not in example:
                    example[key] = {
                        "phrase": phrase,
                        "chunk": index,
                        "page": chunk.location["page"],
                        "section": chunk.location["section"],
                    }
            previous = word
        documents.update(seen)
    # The local corpus consists solely of this version's indexable passages.
    scores = {
        key: (1 + math.log(n)) * (1 + math.log((len(chunks) + 1) / (1 + documents[key])))
        for key, n in counts.items()
    }
    return [
        {**example[k], "weight": round(scores[k], 4)}
        for k in sorted(scores, key=lambda k: (-scores[k], -len(k.split()), k))[:12]
    ]


def highlights(chunks: list[Passage]) -> list[dict[str, Any]]:
    hits: dict[str, dict[str, Any]] = {}
    for i, chunk in enumerate(chunks):
        loc = chunk.location
        for sentence in re.split(r"(?<=[.?!])\s+", loc["quote"]):
            if not 20 <= len(sentence) <= 500:
                continue
            for name, pattern in CUES.items():
                if name not in hits and (
                    name.casefold() == loc["section"].casefold()
                    or re.search(pattern, sentence, re.I)
                ):
                    hits[name] = {"label": name, "text": sentence, "chunk": i, "page": loc["page"]}
            if loc["section"] == "Abstract" and "Abstract" not in hits:
                hits["Abstract"] = {
                    "label": "Abstract",
                    "text": sentence,
                    "chunk": i,
                    "page": loc["page"],
                }
    return list(hits.values())


@lru_cache(maxsize=1)
def prototypes(model: Encoder) -> dict[str, list[float]]:
    return dict(
        zip(
            PROTOTYPES,
            model.encode([next(model.windows(v)) for v in PROTOTYPES.values()]),
            strict=True,
        )
    )


def classify(model: Encoder, vector: list[float]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for name, prototype in prototypes(model).items():
        score = math.fsum(a * b for a, b in zip(vector, prototype, strict=True))
        if score >= THRESHOLD:
            candidates.append(
                {"domain": name, "cosine": round(score, 4), "prototype": PROTOTYPES[name]}
            )
    return sorted(candidates, key=lambda c: -float(c["cosine"]))[:3]


def analyze(source: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    model = encoder()
    if "sections" in source:
        chunks, clipped = split(source["sections"], model, settings().nlp_max_chunks)
        if not chunks:
            raise ValueError("No body text.")
        vectors = model.encode([chunk.window for chunk in chunks])
        summary = normalize(source["summary"])[0]
        body = model.aggregate(vectors)
        document = model.aggregate([body, model.text(summary)]) if summary else body
        rows: list[dict[str, Any]] = [{"kind": "manuscript", "ordinal": 0, "embedding": document}]
        rows.extend(
            {"kind": "chunk", "ordinal": i, **chunk.location, "embedding": vectors[i]}
            for i, chunk in enumerate(chunks)
        )
        return {
            "keywords": keywords(chunks),
            "domains": classify(model, document),
            "threshold": THRESHOLD,
            "highlights": highlights(chunks),
            "truncated": clipped,
            "chunks": len(chunks),
            "pages": len({c.location["page"] for c in chunks}),
            "extraction_id": source["extraction_id"],
            "source_sha256": source["sha256"],
        }, rows
    rows = []
    if source["profile"].strip():
        rows.append({"kind": "profile", "ordinal": 0, "embedding": model.text(source["profile"])})
    for i, work in enumerate(source["publications"]):
        rows.append(
            {
                "kind": "publication",
                "ordinal": i,
                "publication_id": work["id"],
                "embedding": model.text(work["text"]),
            }
        )
    if not rows:
        raise ValueError("No reviewer evidence.")
    return {
        "publications": len(source["publications"]),
        "profile": bool(source["profile"].strip()),
    }, rows
