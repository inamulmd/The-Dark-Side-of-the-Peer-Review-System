"""Section-aware text alignment and conservative review follow-up cues."""

import re
from difflib import SequenceMatcher

from app.ai.disagreement import cosine, vectors
from app.ai.rag import Data

MANUAL = "Requires Manual Verification"
STATES = ("Addressed", "Partially Addressed", "Unaddressed", MANUAL)
LIMIT = 3000
SEMANTIC_LIMIT = 96


def passages(sections: list[Data]) -> list[Data]:
    output = []
    for section in sections:
        for sentence in re.split(r"(?<=[.!?])\s+|\n\n", section["text"]):
            line = " ".join(sentence.split())
            for start in range(0, len(line), 620):
                output.append(
                    dict(
                        page=section["page"],
                        section=section["name"],
                        quote=line[start : start + 620],
                    )
                )
    return output


def terms(value: str) -> set[str]:
    return set(re.findall(r"\b[a-z0-9]{4,}\b", value.lower())) - {
        "that",
        "this",
        "with",
        "from",
        "should",
        "please",
        "clarify",
        "more",
        "provide",
        "detail",
        "details",
        "paper",
        "study",
        "about",
        "have",
        "which",
    }


def compare(before: list[Data], after: list[Data], concerns: list[Data], letter: str) -> Data:
    old, new = passages(before), passages(after)
    # Bound quadratic alignment and CPU work. Never infer an omission outside the window.
    clipped = max(len(old), len(new)) > LIMIT
    left, right = old[:LIMIT], new[:LIMIT]
    a = [(s["section"], s["quote"]) for s in left]
    b = [(s["section"], s["quote"]) for s in right]
    changes: list[Data] = []
    changed: set[int] = set()
    for tag, i, j, k, end in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        changed.update(range(k, end))
        for t in range(max(j - i, end - k)):
            changes.append(
                dict(
                    before=left[i + t] if i + t < j else None,
                    after=right[k + t] if k + t < end else None,
                    similarity=None,
                    old_index=i + t,
                    new_index=k + t,
                )
            )
    # Prioritize edits across the entire document when the semantic budget is smaller.
    queries = concerns[:50]

    def selected(parts: list[Data], side: str) -> list[int]:
        index_key = "old_index" if side == "before" else "new_index"
        edits = [row[index_key] for row in changes if row[side]]
        return list(dict.fromkeys([*edits, *range(len(parts))]))[:SEMANTIC_LIMIT]

    old_ids = selected(left, "before")
    new_ids = selected(right, "after")
    sampled = len(old_ids) < len(left) or len(new_ids) < len(right)
    vec = vectors(
        [left[j]["quote"] for j in old_ids]
        + [right[j]["quote"] for j in new_ids]
        + [c["text"] for c in queries]
    )
    old_vec = dict(zip(old_ids, vec, strict=False))
    new_vec = dict(zip(new_ids, vec[len(old_ids) :], strict=False))
    for row in changes:
        if (
            row["before"]
            and row["after"]
            and row["old_index"] in old_vec
            and row["new_index"] in new_vec
        ):
            row["similarity"] = cosine(old_vec[row["old_index"]], new_vec[row["new_index"]])
    for i, c in enumerate(concerns):
        c.update(
            suggested=MANUAL,
            before=None,
            after=None,
            reason="Inspect the original PDFs and response letter.",
        )
        if i >= len(queries) or not vec:
            continue
        query = vec[len(old_ids) + len(new_ids) + i]
        best = -1.0
        modified = False
        for side, parts, embeddings in (("before", left, old_vec), ("after", right, new_vec)):
            matches = [
                (cosine(query, vector), t)
                for t, vector in embeddings.items()
                if parts[t]["section"] not in ("References", "Front matter")
            ]
            if not matches:
                continue
            similarity, index = max(matches)
            if similarity < 0.2:
                continue
            c[side] = {**parts[index], "similarity": similarity}
            if side == "after":
                best = similarity
                modified = index in changed
        if clipped or sampled or not c["after"] or not c["before"]:
            continue
        overlap = terms(c["text"]) & terms(c["after"]["quote"])
        if not modified and best >= 0.5 and overlap:
            c.update(
                suggested="Unaddressed",
                reason="Closest passage is unchanged. Check for changes elsewhere.",
            )
        elif modified and best >= 0.55 and len(overlap) >= 2 and overlap & terms(letter):
            c.update(
                suggested="Addressed",
                reason="A related passage changed and the letter uses a shared term.",
            )
        elif modified and best >= 0.35 and overlap:
            c.update(
                suggested="Partially Addressed",
                reason="A related passage changed. Verify the substance.",
            )
    return dict(
        changes=changes,
        concerns=concerns,
        clipped=clipped,
        limit=LIMIT,
        sampled=sampled,
        semantic_limit=SEMANTIC_LIMIT,
        semantic=bool(vec),
        before_count=len(old),
        after_count=len(new),
    )
