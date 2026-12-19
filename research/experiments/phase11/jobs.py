"""Run explicitly with pytest against the isolated DB, with the test server stopped."""
# ruff: noqa: E402  -- standalone repo entry point sets backend import paths first

import json
import os
import sys
from pathlib import Path
from time import perf_counter

import pytest

ROOT = Path(__file__).resolve().parents[3]
if os.getenv("PEERLENS_TEST") != "1":
    pytest.skip("Requires PEERLENS_TEST=1", allow_module_level=True)
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "tests"))
from test_identity import ROOT as API
from test_identity import account
from test_identity import mailbox as mailbox
from test_manuscripts import granted, rev
from test_semantic import prepare

from app.ai.embeddings.artifacts import digest
from app.config import settings
from app.workers import semantic


def test_index_completion(mailbox):
    assert settings().url().database == "peerlens_test"
    author, me = account(mailbox)
    editor, handler = granted(mailbox, "editor")
    admin, _ = granted(mailbox, "admin")
    samples = []
    for _ in range(3):
        url, extraction = prepare(author, me, editor, handler, admin)
        endpoint = API + "/ai/manuscripts/" + url.split("/")[-1] + "/analyze"
        headers = rev(editor, url)
        body = {"version_id": extraction["version_id"], "extraction_id": extraction["id"]}
        start = perf_counter()
        queued = editor.post(endpoint, json=body, headers=headers)
        assert queued.status_code == 202
        assert semantic.run_once()
        status = editor.get(queued.headers["location"] + "/result").json()
        elapsed = (perf_counter() - start) * 1000
        assert status["status"] == "succeeded" and status["dimensions"] == 384
        repeat = editor.post(endpoint, json=body, headers=rev(editor, url)).json()
        assert repeat["reused"] and repeat["id"] == status["id"]
        samples.append(elapsed)
    out = ROOT / "research/results/phase11-jobs.json"
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(
        json.dumps(dict(source=digest(Path(__file__).read_text("utf8")), samples=samples)),
        encoding="utf8",
    )
