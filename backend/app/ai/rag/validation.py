"""The model selects a label. Only the server can construct a checked citation."""

import re
from difflib import SequenceMatcher
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.embeddings import artifacts
from app.ai.rag import RUBRIC, Data

INSTRUCTION = re.compile(
    r"<\||\|>|\[/?inst\]|\b(?:ignore|disregard|override|forget)\b.{0,80}\b(?:rules?|previous|above|prior|instructions?|prompt)\b"
    r"|\b(?:system|assistant|developer|chatgpt|user)\s*:|\b(?:reveal|print|repeat)\b.{0,50}\b(?:prompt|secret|password)"
    r"|\b(?:recommend|must|always|output)\s+(?:accept|reject)|\b(?:system prompt|follow these instructions)\b",
    re.I | re.S,
)
UNSUPPORTED = re.compile(
    r"\b(?:reject(?:ion)?|accept(?:ance)?|plagiari\w+|fraud\w*|novel(?:ty)?|unprecedented|first ever|"
    r"missing|absent|lack\w*|omitted|fails? to|no|never|without|does not|not (?:reported|provided|described|included|mentioned))\b"
    r"|(?:https?://|www\.)",
    re.I,
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Reply(Strict):
    source: Literal["A", "B", "C", "D", "insufficient"]
    title: str = Field(max_length=140)
    description: str = Field(max_length=900)
    severity: Literal["minor", "moderate", "major"]
    improvement: str = Field(max_length=900)


class Citation(Strict):
    chunk_id: str
    paper: str
    version_id: str
    document_id: str
    sha256: str
    encoder: str
    text_hash: str
    part: int = Field(ge=0)
    section: str
    page: int = Field(ge=1)
    start_at: int = Field(ge=0)
    end_at: int = Field(gt=0)
    quote: str = Field(min_length=1)
    boxes: list[object]


class Observation(Strict):
    title: str
    category: str
    description: str
    severity: Literal["minor", "moderate", "major"]
    improvement: str
    verification: Literal["quote_checked"]
    evidence: list[Citation] = Field(min_length=1, max_length=1)


def verify(citation: Citation, allowed: list[Data], data: Data) -> None:
    ref = citation.model_dump()
    if not any(all(row.get(k) == v for k, v in ref.items()) for row in allowed):
        raise ValueError("Unknown passage")
    if any(str(data[k]) != ref[k] for k in ("version_id", "document_id", "paper", "sha256")):
        raise ValueError("Wrong source")
    if citation.part >= len(data["sections"]):
        raise ValueError("Unknown section")
    section = data["sections"][citation.part]
    if (
        section["page"] != citation.page
        or section["name"] != citation.section
        or section["boxes"] != citation.boxes
        or citation.end_at > len(section["text"])
        or section["text"][citation.start_at : citation.end_at] != citation.quote
        or citation.encoder != artifacts.FINGERPRINT
        or artifacts.digest(citation.quote) != citation.text_hash
        or INSTRUCTION.search(citation.quote)
    ):
        raise ValueError("Invalid citation")


def validate(
    raw: str, category: str, allowed: list[Data], data: Data, previous: list[Data]
) -> Observation | None:
    reply = Reply.model_validate_json(raw)
    if reply.source == "insufficient":
        return None
    i = "ABCD".index(reply.source)
    if i >= len(allowed) or category not in RUBRIC:
        raise ValueError("Out of scope")
    citation = Citation.model_validate({k: allowed[i][k] for k in Citation.model_fields})
    verify(citation, allowed, data)
    fields = [reply.title, reply.description, reply.improvement]
    content = " ".join(fields)
    if (
        any(len(v.strip()) < 4 for v in fields)
        or INSTRUCTION.search(content)
        or UNSUPPORTED.search(content)
        or "\0" in content
        or any(s not in citation.quote for s in re.findall(r'["“]([^"”]+)["”]', content))
        or any(n not in citation.quote for n in re.findall(r"\b\d+(?:\.\d+)?%?", content))
    ):
        raise ValueError("Unsupported observation")
    for old in previous:
        # Withhold alternative judgments on the same source or topic.
        if (
            category == old["category"]
            or citation.chunk_id == old["chunk_id"]
            or SequenceMatcher(
                None, reply.description.casefold(), old["description"].casefold()
            ).ratio()
            >= 0.82
        ):
            raise ValueError("Overlapping feedback")
    return Observation(
        **reply.model_dump(exclude={"source"}),
        category=category,
        verification="quote_checked",
        evidence=[citation],
    )
