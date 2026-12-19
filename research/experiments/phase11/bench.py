"""Local measurements. Only the fixed loopback health route receives HTTP requests."""

import io
import json
import platform
import sys
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection, HTTPException
from time import perf_counter

import psutil
from metrics import timing
from ranking import pool, score
from reportlab.pdfgen.canvas import Canvas

from app.ai.embeddings import encoder
from app.ai.recommendation import DEFAULT
from app.workers.pdf import parse


def timed(fn):
    start = perf_counter()
    fn()
    return (perf_counter() - start) * 1000


def health():
    conn = HTTPConnection("127.0.0.1", 8000, timeout=8)
    try:
        conn.request("GET", "/api/v1/health")
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(1024))["status"] == "ready"
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return False
    finally:
        conn.close()


def request(_):
    start = perf_counter()
    ok = health()
    return ((perf_counter() - start) * 1000, ok)


def measure(fn, n=30, warmups=5):
    for _ in range(warmups):
        fn()
    samples = [timed(fn) for _ in range(n)]
    return dict(**timing(samples), samples=samples, warmups=warmups)


def run(panel, jobs, api):
    q = panel["cases"][0]
    profiles = pool(panel)
    out = {}

    def embed():
        encoder().text(q["abstract"])

    out["First embedding incl. load"] = measure(embed, 1, 0)
    out["Embedding"] = measure(embed)
    out["Ranking A–D together"] = measure(
        lambda: score(panel, q, profiles, DEFAULT, encoder().text)
    )
    buf = io.BytesIO()
    pdf = Canvas(buf, invariant=1)
    pdf.drawString(40, 740, "Synthetic extraction benchmark")
    pdf.drawString(40, 700, "Abstract: The sensor records water levels each hour during winter.")
    pdf.save()
    raw = buf.getvalue()

    def extract():
        if parse(raw, "extract").get("page_count") != 1:
            raise RuntimeError("Build the local PDF parser image before measuring")

    out["One page incl. container"] = dict(**measure(extract, 3, 0), pdf_bytes=len(raw))
    bad = parse(b"invalid synthetic input", "extract")
    if bad.get("error") != "invalid_pdf":
        raise RuntimeError("Invalid PDF not classified")
    out["Valid extraction after rejection"] = measure(extract, 1, 0)
    if jobs:
        out["Index job incl. enqueue and fetch"] = dict(**timing(jobs), samples=jobs)
    if api:
        for concurrency in (1, 5, 10):
            with ThreadPoolExecutor(max_workers=concurrency) as executor:
                warm = list(executor.map(request, range(5)))
                start = perf_counter()
                results = list(executor.map(request, range(30)))
                seconds = perf_counter() - start
            samples = [ms for ms, ok in results if ok]
            out[f"Health · {concurrency} client{'' if concurrency == 1 else 's'}"] = dict(
                **timing(samples),
                samples=samples,
                errors=30 - len(samples),
                attempts=30,
                success_per_second=len(samples) / seconds,
                failed_ms=[ms for ms, ok in results if not ok],
                warmup_errors=sum(not ok for _, ok in warm),
            )
    if sys.platform == "win32":
        peak = psutil.Process().memory_info().peak_wset
    else:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
            1 if sys.platform == "darwin" else 1024
        )
    return dict(
        metrics=out,
        peak_runner_mib=peak / 2**20,
        cpu=platform.processor(),
        logical_cpus=psutil.cpu_count(),
        abstract_bytes=len(q["abstract"].encode()),
        profiles=len(profiles),
    )
