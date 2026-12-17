"""Model provisioning is explicit. The inference path never performs a download."""

import hashlib
import json
import os
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path

REPO = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DIRECTORY = Path(__file__).resolve().parents[4] / "model-cache" / f"minilm-{REVISION}"
FILES = {
    "onnx/model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "1_Pooling/config.json": "4be450dde3b0273bb9787637cfbd28fe04a7ba6ab9d36ac48e92b11e350ffc23",
    "sentence_bert_config.json": "fc1993fde0a95c24ec6c022539d41cf6e2f7c9721e5415d6fb6897472a9cd4b7",
}
DIM = 384
BUDGET = 256
CONTRACT = {
    "repo": REPO,
    "revision": REVISION,
    "license": "Apache-2.0",
    "files": FILES,
    "dimension": DIM,
    "pooling": "attention-masked mean, L2",
    "prefix": "",
    "dtype": "float32",
    "tokens": BUDGET,
    "libraries": {key: version(key) for key in ("numpy", "tokenizers", "onnxruntime")},
}


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


FINGERPRINT = digest(CONTRACT)


class Unavailable(RuntimeError):
    pass


def matches(path: Path, expected: str) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest() == expected


def verify() -> None:
    for name, expected in FILES.items():
        if not matches(DIRECTORY / Path(name).name, expected):
            raise Unavailable("Missing or incompatible encoder artifacts.")


def install() -> None:
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = DIRECTORY / Path(name).name
        if matches(path, expected):
            continue
        with tempfile.TemporaryDirectory(dir=DIRECTORY) as tmp:
            download = Path(tmp) / "download"
            subprocess.run(
                [
                    "curl.exe" if os.name == "nt" else "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--proto",
                    "=https",
                    "--retry",
                    "3",
                    "--max-time",
                    "300",
                    f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}",
                    "--output",
                    str(download),
                ],
                check=True,
            )
            if not matches(download, expected):
                raise Unavailable(f"Checksum mismatch for {name}.")
            download.replace(path)
    verify()
    print(f"Verified {REPO} at {REVISION} ({DIM} dimensions)")


if __name__ == "__main__":
    install()
