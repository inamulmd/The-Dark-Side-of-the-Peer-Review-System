"""Normalize for indexing while retaining character offsets in the immutable extraction."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from app.ai.embeddings import Encoder, Window

JOIN = re.compile(r"(?<=[a-z]{2})-\r?\n[ \t]*(?=[a-z]{3})")


def normalize(raw: str) -> tuple[str, list[tuple[int, int]]]:
    chars: list[str] = []
    spans: list[tuple[int, int]] = []
    i = 0
    while i < len(raw):
        match = JOIN.match(raw, i)
        if match:
            i = match.end()
            continue
        end = i + 1
        if raw[i].isspace():
            while end < len(raw) and raw[end].isspace():
                end += 1
            token = " " if chars and end < len(raw) else ""
        else:
            while end < len(raw) and unicodedata.combining(raw[end]):
                end += 1
            token = unicodedata.normalize("NFC", raw[i:end])
        chars.append(token)
        spans.extend([(i, end)] * len(token))
        i = end
    return "".join(chars), spans


@dataclass
class Passage:
    window: Window
    text: str
    location: dict[str, Any]


def split(sections: list[dict[str, Any]], model: Encoder, limit: int) -> tuple[list[Passage], bool]:
    output: list[Passage] = []
    has_body = any(
        s["name"] not in {"References", "Front matter"} and s["text"].strip() for s in sections
    )
    for part, section in enumerate(sections):
        if section["name"] == "References" or (has_body and section["name"] == "Front matter"):
            continue
        raw = section["text"]
        clean, spans = normalize(raw)
        if not any(c.isalpha() for c in clean):
            continue
        for window in model.windows(clean):
            if len(output) == limit:
                return output, True
            start = spans[window.start][0]
            end = spans[window.end - 1][1]
            output.append(
                Passage(
                    window,
                    clean[window.start : window.end],
                    {
                        "page": section["page"],
                        "section": section["name"],
                        "part": part,
                        "start_at": start,
                        "end_at": end,
                        "quote": raw[start:end],
                    },
                )
            )
    return output, False
