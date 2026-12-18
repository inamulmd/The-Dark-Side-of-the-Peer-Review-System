"""PDF sandbox entry point. Receives one PDF on stdin, emits one JSON result."""

import io
import json
import logging
import re
import sys
from collections import Counter
from typing import Any

import pdfplumber
from pypdf import PdfReader

MAX_PAGES = 50
MAX_BYTES = 20 * 1024 * 1024
MAX_OUTPUT = 8 * 1024 * 1024

HEADINGS = {
    "abstract": "Abstract",
    "keywords": "Keywords",
    "key words": "Keywords",
    "index terms": "Keywords",
    "introduction": "Introduction",
    "background": "Background",
    "literature review": "Literature review",
    "related work": "Related work",
    "related works": "Related work",
    "materials and methods": "Methodology",
    "method": "Methodology",
    "methods": "Methodology",
    "methodology": "Methodology",
    "proposed approach": "Proposed approach",
    "proposed framework": "Proposed framework",
    "proposed method": "Proposed method",
    "proposed system": "Proposed system",
    "proposed evaluation": "Proposed evaluation",
    "evaluation": "Evaluation",
    "evaluation plan": "Evaluation plan",
    "experimental setup": "Experimental setup",
    "experiments": "Experiments",
    "results": "Results",
    "results and discussion": "Results and discussion",
    "discussion": "Discussion",
    "conclusions": "Conclusion",
    "conclusion": "Conclusion",
    "conclusion and future work": "Conclusion",
    "limitations": "Limitations",
    "references": "References",
    "bibliography": "References",
    "acknowledgements": "Acknowledgements",
}
NUMBERING = re.compile(r"^(?:\d+(?:\.\d+)*|[ivxlcdm]+)[.)]?\s+", re.I)
CAPTION = re.compile(r"^(?:fig(?:ure)?\.?|table)\s+(?:\d+|[IVX]+)\b", re.I)


class Rejected(Exception):
    pass


def inspect_pdf(data: bytes) -> int:
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise Rejected("invalid_pdf")
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted:
        raise Rejected("encrypted_pdf")
    root = reader.root_object
    if any(k in root for k in ("/OpenAction", "/AA", "/AcroForm", "/Collection")):
        raise Rejected("interactive_pdf")
    names = root.get("/Names")
    if names and any(k in names.get_object() for k in ("/EmbeddedFiles", "/JavaScript")):
        raise Rejected("interactive_pdf")
    count = len(reader.pages)
    if not 1 <= count <= MAX_PAGES:
        raise Rejected("page_limit")
    for page in reader.pages:
        if "/AA" in page:
            raise Rejected("interactive_pdf")
        for ref in page.get("/Annots", []).get_object() if "/Annots" in page else []:
            annotation = ref.get_object()
            if annotation.get("/Subtype") != "/Link" or "/AA" in annotation:
                raise Rejected("interactive_pdf")
            if "/A" in annotation:
                action = annotation["/A"]
                if "/Next" in action or action.get("/S") not in ("/URI", "/GoTo"):
                    raise Rejected("interactive_pdf")
                if action.get("/S") == "/URI" and not str(
                    action.get("/URI", "")
                ).lower().startswith(("https://", "http://", "mailto:")):
                    raise Rejected("interactive_pdf")
    return count


def section(line: str) -> tuple[str, str] | None:
    candidate = NUMBERING.sub("", line).strip().strip(":.").casefold()
    if candidate in HEADINGS:
        return HEADINGS[candidate], ""
    match = re.match(r"^(Abstract|Key ?words|Index terms)\s*[:.—–-]\s*(.+)", line, re.I)
    if match:
        return HEADINGS[match[1].lower()], match[2]
    return None


def rows_for(page: Any) -> tuple[list[dict[str, Any]], bool]:
    """Split aligned words across a consistent central gutter, preserving full-width lines."""
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"])):
        if not lines or abs(word["top"] - lines[-1][0]["top"]) > 3:
            lines.append([])
        lines[-1].append(word)
    center = page.width / 2
    rows: list[dict[str, Any]] = []
    pairs = 0

    def add(words: list[dict[str, Any]]) -> None:
        x0, x1 = words[0]["x0"], words[-1]["x1"]
        box = [
            round(float(v), 2)
            for v in (x0, min(w["top"] for w in words), x1, max(w["bottom"] for w in words))
        ]
        rows.append({"text": " ".join(w["text"] for w in words), "box": box})

    for line in lines:
        line.sort(key=lambda w: w["x0"])
        gap = next(
            (
                i
                for i in range(1, len(line))
                if line[i - 1]["x1"] < center < line[i]["x0"]
                and line[i]["x0"] - line[i - 1]["x1"] >= page.width * 0.035
            ),
            None,
        )
        if gap:
            add(line[:gap])
            add(line[gap:])
            pairs += 1
        else:
            add(line)
    left = [r for r in rows if r["box"][2] < center]
    right = [r for r in rows if r["box"][0] > center]
    two = pairs >= 3 or (
        len(left) >= 4
        and len(right) >= 4
        and min(left[-1]["box"][1], right[-1]["box"][1])
        > max(left[0]["box"][1], right[0]["box"][1])
    )
    if two:
        # Full-width titles, section breaks and footers divide the page into bands.
        ordered = []
        band: list[dict[str, Any]] = []
        for row in rows:
            x0, _, x1, _ = row["box"]
            if x0 <= center <= x1:
                ordered.extend(sorted(band, key=lambda r: r["box"][0] > center))
                band = []
                ordered.append(row)
            else:
                band.append(row)
        rows = ordered + sorted(band, key=lambda r: r["box"][0] > center)
    return rows, two


def margin_key(row: dict[str, Any], height: float) -> str:
    if row["box"][1] < height * 0.08 or row["box"][3] > height * 0.92:
        return re.sub(r"\d+", "#", row["text"].casefold())
    return ""


def title_span(boxes: list[list[float]], page_height: float) -> tuple[int, int]:
    """Use line heights and vertical spacing to separate a title from headers and authors."""
    heights = [box[3] - box[1] for box in boxes]
    start = 0
    if len(boxes) > 1:
        gap = boxes[1][1] - boxes[0][3]
        if (boxes[0][1] < 0.04 * page_height and gap > 2 * heights[0]) or (
            boxes[0][1] < 0.08 * page_height and gap > heights[0] and heights[1] >= 1.4 * heights[0]
        ):
            start = 1
    # Join tightly spaced title lines only with evidence of smaller text below.
    size = heights[start]
    stop = start + 1
    while (
        stop < min(len(boxes), start + 5)
        and 0.9 * size <= heights[stop] <= 1.1 * size
        and 0 <= boxes[stop][1] - boxes[stop - 1][3] <= 0.6 * size
    ):
        stop += 1
    if stop == len(boxes) or heights[stop] > 0.82 * size:
        stop = start + 1
    return start, stop


def extract(data: bytes) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    repeats: Counter[str] = Counter()
    size = 0
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            rows, two = rows_for(page)
            height = float(page.height)
            repeats.update({margin_key(row, height) for row in rows})
            size += sum(len(row["text"]) for row in rows)
            if size > 1_500_000:
                raise Rejected("content_limit")
            tables = [{"box": list(t.bbox), "cells": t.extract()} for t in page.find_tables()[:8]]
            pages.append(
                {
                    "page": page.page_number,
                    "width": float(page.width),
                    "height": height,
                    "columns": 2 if two else 1,
                    "lines": rows,
                    "tables": tables,
                }
            )
            page.close()
    current = "Front matter"
    flags = []
    sections: list[dict[str, Any]] = []
    metadata: dict[str, str] = {}
    for page_data in pages:
        n = page_data["page"]
        kept = []
        captions = []
        for row in page_data.pop("lines"):
            key = margin_key(row, page_data["height"])
            if key and (
                key == "#"
                or (repeats[key] >= max(2, len(pages) * 0.6) and not section(row["text"]))
            ):
                continue
            line = row["text"].strip()
            heading = section(line)
            if heading:
                current, remainder = heading
            else:
                remainder = line
            if CAPTION.match(line):
                captions.append(row)
            if not sections or sections[-1]["page"] != n or heading:
                sections.append(
                    {
                        "page": n,
                        "name": current,
                        "heading": line if heading and not remainder else "",
                        "text": "",
                        "boxes": [],
                    }
                )
            part = sections[-1]
            part["boxes"].append(row["box"])
            if remainder:
                part["text"] += ("\n" if part["text"] else "") + remainder
            kept.append(line)
        body = "\n".join(kept)
        page_data.update(characters=len(body), captions=captions)
        if len(body) < 50 or (body.count("\ufffd") / max(len(body), 1) > 0.05):
            flags.append(f"Page {n} has little readable text. Check the original.")
        if page_data["columns"] == 2:
            flags.append(f"Page {n} appears to have two columns. Check reading order.")
    for part in sections:
        value = part["text"].strip()
        if not value:
            continue
        if part["name"] == "Front matter" and part["page"] == 1:
            lines = value.splitlines()
            # Preserve isolated running heads as source text, but skip them for title inference.
            start, stop = title_span(part["boxes"], pages[0]["height"])
            if start:
                flags.append("Possible running header on page 1. Check the extracted title.")
            metadata["title"] = " ".join(lines[start:stop])[:500]
            if len(lines) > stop:
                metadata["byline"] = "\n".join(lines[stop : stop + 5])[:1000]
        if part["name"] in ("Abstract", "Keywords"):
            field = part["name"].lower()
            metadata[field] = (metadata.get(field, "") + " " + value).strip()[:10000]
    if not any(p["characters"] for p in pages):
        raise Rejected("no_text")
    if not any(p["name"] != "Front matter" for p in sections):
        flags.append("No standard section headings detected. Check the document structure.")
    return {"pages": pages, "sections": sections, "flags": flags, "metadata": metadata}


def run(data: bytes, mode: str) -> dict[str, Any]:
    try:
        if not 0 < len(data) <= MAX_BYTES:
            raise Rejected("size_limit")
        count = inspect_pdf(data)
        result: dict[str, Any] = {"page_count": count}
        if mode == "extract":
            result.update(extract(data))
        if len(json.dumps(result)) > MAX_OUTPUT:
            raise Rejected("content_limit")
        return result
    except Rejected as exc:
        return {"error": str(exc)}
    except Exception:
        # No raw PDF strings, tracebacks or parser diagnostics may leave the sandbox.
        return {"error": "invalid_pdf"}


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    print(json.dumps(run(sys.stdin.buffer.read(MAX_BYTES + 1), sys.argv[1]), allow_nan=False))
