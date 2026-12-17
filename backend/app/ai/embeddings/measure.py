"""Measure a fresh local CPU process using only public, synthetic engineering probes."""

import json
import sys
import time
from pathlib import Path

import psutil  # type: ignore[import-untyped]

from app.ai.embeddings import artifacts, encoder


def run() -> None:
    fixture = Path(__file__).resolve().parents[4] / "research/datasets/manifests/phase5-smoke.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    assert data["scope"] == "synthetic engineering checks only"
    process = psutil.Process()
    start = time.perf_counter()
    model = encoder()
    chunks = [w for item in data["texts"] for w in model.windows(item)]
    vectors = model.encode(chunks)
    cold = time.perf_counter() - start
    start = time.perf_counter()
    model.encode(chunks)
    warm = time.perf_counter() - start
    if sys.platform == "win32":
        peak = process.memory_info().peak_wset
    else:
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
            1 if sys.platform == "darwin" else 1024
        )
    print(
        json.dumps(
            {
                "dimensions": len(vectors[0]),
                "windows": len(chunks),
                "peak_process_MiB": round(peak / 1048576, 1),
                "cold_seconds": round(cold, 3),
                "warm_seconds": round(warm, 3),
                "fingerprint": artifacts.FINGERPRINT,
                "fixture_hash": artifacts.digest(data),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
