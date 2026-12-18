"""Fixed retrieval smoke test with page-level relevance labels and no LLM dependency."""

import io

from reportlab.pdfgen.canvas import Canvas
from test_identity import ROOT
from test_identity import mailbox as mailbox
from test_reviews import accepted


def study():
    buf = io.BytesIO()
    doc = Canvas(buf, pagesize=(600, 800))
    for lines in (
        [
            "Synthetic sensor study",
            "Abstract: We measure instrument performance.",
            "1. Methods",
            "We used a calibrated spectrometer to record solar irradiance.",
        ],
        ["2. Results", "The median measurement error was reported in millivolts."],
        ["3. Discussion", "Cloud cover limits generalization to tropical regions."],
    ):
        for i, line in enumerate(lines):
            doc.drawString(40, 710 - 25 * i, line)
        doc.showPage()
    doc.save()
    return buf.getvalue()


def test_page_ranks(mailbox, monkeypatch):
    monkeypatch.setattr("test_semantic.fixture_pdf", study)
    reviewer, _, _, _, version, _, assignment, _ = accepted(mailbox)
    path = ROOT + "/assignments/" + assignment + "/evidence"
    ranks = []
    for query, target in [("solar irradiance", 1), ("measurement error", 2), ("cloud cover", 3)]:
        result = reviewer.post(path, json={"q": query})
        assert result.status_code == 200, result.text
        items = result.json()["items"]
        assert len({p["page"] for p in items}) >= 3
        assert all(p["version_id"] == version for p in items)
        rank = next((i for i, p in enumerate(items, 1) if p["page"] == target), 0)
        ranks.append(rank)
        replay = reviewer.post(path, json={"q": query}).json()["items"]
        assert [p["chunk_id"] for p in items] == [p["chunk_id"] for p in replay]
        assert items[0]["lexical"] == 1
    hit = sum(rank == 1 for rank in ranks) / len(ranks)
    reciprocal = sum(1 / rank for rank in ranks if rank) / len(ranks)
    assert (hit, reciprocal) == (1, 1), ranks
