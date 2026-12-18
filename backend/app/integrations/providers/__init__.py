"""Opt-in provisioning, offline inference in a time-limited local child process."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from app.ai.embeddings.artifacts import digest, matches
from app.config import settings

REPO = "Qwen/Qwen2.5-1.5B-Instruct-GGUF"
REVISION = "91cad51170dc346986eccefdc2dd33a9da36ead9"
SHA = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
MODEL = Path(__file__).resolve().parents[4] / "model-cache" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
CONTRACT = {
    "repo": REPO,
    "revision": REVISION,
    "sha256": SHA,
    "quantization": "Q4_K_M",
    "runtime": "llama-cpp-python 0.3.19",
    "temperature": 0,
    "seed": 42,
    "context": 2048,
    "input_limit": 1750,
    "output_limit": 240,
    "prompt": "review-v1",
}
FINGERPRINT = digest(CONTRACT)


class Offline(Exception):
    pass


def available() -> bool:
    return (
        settings().review_ai
        and MODEL.is_file()
        and importlib.util.find_spec("llama_cpp") is not None
    )


def install() -> None:
    MODEL.parent.mkdir(exist_ok=True)
    if not matches(MODEL, SHA):
        part = MODEL.with_suffix(".gguf.part")
        subprocess.run(
            [
                "curl.exe" if os.name == "nt" else "curl",
                "-fsSL",
                "--proto",
                "=https",
                "--retry",
                "3",
                "--connect-timeout",
                "25",
                "--max-time",
                "3600",
                "-o",
                str(part),
                f"https://huggingface.co/{REPO}/resolve/{REVISION}/{MODEL.name}?download=true",
            ],
            check=True,
        )
        if not matches(part, SHA):
            raise Offline("Model digest mismatch.")
        part.replace(MODEL)
    print(f"Verified {REPO} {SHA}")


def generate(category: str, focus: str, passages: list[str]) -> dict[str, Any]:
    if not available() or not matches(MODEL, SHA):
        raise Offline("Local generation unavailable")
    payload = {"model": str(MODEL), "category": category, "focus": focus, "passages": passages}
    try:
        completed = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).with_name("local.py"))],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=65 if category == "_verify" else 115,
            check=True,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in {
                    "PATH",
                    "WINDIR",
                    "SYSTEMROOT",
                    "TEMP",
                    "TMP",
                    "LOCALAPPDATA",
                    "USERPROFILE",
                    "APPDATA",
                }
            },
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        result: dict[str, Any] = json.loads(completed.stdout)
        return result
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise Offline("Model execution failed") from exc
