"""A single, lazy, local CPU session. Every span uses the pinned WordPiece tokenizer."""

from collections.abc import Iterator
from dataclasses import dataclass
from threading import RLock
from typing import Any

from app.ai.embeddings import artifacts
from app.config import settings

LOCK = RLock()


@dataclass
class Window:
    start: int
    end: int
    ids: list[int]


class Encoder:
    def __init__(self) -> None:
        artifacts.verify()
        import numpy as np
        import onnxruntime as ort  # type: ignore[import-untyped]
        from tokenizers import Tokenizer

        self.np = np
        self.tokenizer = Tokenizer.from_file(str(artifacts.DIRECTORY / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(artifacts.DIRECTORY / "model.onnx"),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        if self.session.get_outputs()[0].shape[-1] != artifacts.DIM:
            raise artifacts.Unavailable("Wrong vector dimension.")
        if [self.tokenizer.token_to_id(s) for s in ("[PAD]", "[CLS]", "[SEP]")] != [0, 101, 102]:
            raise artifacts.Unavailable("Unexpected special tokens.")

    def windows(self, value: str) -> Iterator[Window]:
        encoded = self.tokenizer.encode(value, add_special_tokens=False)
        ids, offsets = encoded.ids, encoded.offsets
        stride = artifacts.BUDGET - 2
        for i in range(0, len(ids), stride):
            yield Window(
                offsets[i][0],
                offsets[min(len(ids), i + stride) - 1][1],
                [101, *ids[i : i + stride], 102],
            )

    def encode(self, windows: list[Window]) -> list[list[float]]:
        np = self.np
        items: list[list[float]] = []
        batch = settings().nlp_batch_size
        with LOCK:
            for start in range(0, len(windows), batch):
                group = windows[start : start + batch]
                width = max(len(w.ids) for w in group)
                if width > artifacts.BUDGET:
                    raise ValueError("Token limit exceeded.")
                ids = np.asarray(
                    [w.ids + [0] * (width - len(w.ids)) for w in group], dtype=np.int64
                )
                mask = (ids != 0).astype(np.int64)
                output: Any = self.session.run(
                    None,
                    {
                        "input_ids": ids,
                        "attention_mask": mask,
                        "token_type_ids": np.zeros_like(ids),
                    },
                )[0]
                pooled = (output * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
                norms = np.linalg.norm(pooled, axis=1, keepdims=True)
                if not np.isfinite(norms).all() or (norms <= 0).any():
                    raise artifacts.Unavailable("Invalid vector.")
                items.extend((pooled / norms).astype(np.float32).tolist())
        return items

    def aggregate(self, vectors: list[list[float]]) -> list[float]:
        if not vectors:
            raise ValueError("No indexable content.")
        avg = self.np.mean(vectors, axis=0)
        norm = float(self.np.linalg.norm(avg))
        if norm < 1e-9:
            raise ValueError("No usable signal.")
        return list((avg / norm).tolist())

    def text(self, value: str) -> list[float]:
        return self.aggregate(self.encode(list(self.windows(value))))


_session: Encoder | None = None


def encoder() -> Encoder:
    global _session
    with LOCK:
        if _session is None:
            try:
                _session = Encoder()
            except Exception as exc:
                raise artifacts.Unavailable("Local encoder unavailable.") from exc
        return _session
