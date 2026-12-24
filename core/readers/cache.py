"""Saves every Patram answer in cache/, named by a hash of image, prompt and settings.

Patram is never called twice for the same hash (BRD 10.2). `cache_only` replays answers.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from core.readers.base import Prompt, ReaderBackend, ReaderError
from core.schema import ReaderAnswer, TokenProb


def cache_key(image: bytes, prompt: Prompt, max_tokens: int, model: str) -> str:
    h = hashlib.sha256()
    for part in (hashlib.sha256(image).hexdigest(), prompt.key,
                 hashlib.sha256(prompt.text.encode("utf-8")).hexdigest(),
                 str(max_tokens), "temperature=0", model):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _to_json(answer: ReaderAnswer) -> dict:
    tokens = None if answer.tokens is None else [[t.token, t.prob] for t in answer.tokens]
    return {"text": answer.text, "tokens": tokens, "seconds": answer.seconds,
            "model_name": answer.model_name}


def _from_json(data: dict) -> ReaderAnswer:
    tokens = data.get("tokens")
    return ReaderAnswer(
        text=data["text"],
        tokens=None if tokens is None else tuple(TokenProb(t, float(p)) for t, p in tokens),
        seconds=float(data.get("seconds", 0.0)),
        model_name=data.get("model_name", "unknown"),
    )


class CachedReader(ReaderBackend):
    """Wraps a backend. With `inner=None` it only replays saved answers (cache_only)."""

    def __init__(self, inner: ReaderBackend | None, cache_dir: Path, model: str) -> None:
        self.inner = inner
        self.cache_dir = Path(cache_dir)
        self.model = model
        self.name = inner.name if inner is not None else "cache_only"

    def _path(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json"

    def is_reachable(self) -> bool:
        return True if self.inner is None else self.inner.is_reachable()

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        path = self._path(cache_key(image, prompt, max_tokens, self.model))
        if path.exists():
            return _from_json(json.loads(path.read_text(encoding="utf-8")))
        if self.inner is None:
            raise ReaderError(f"no saved Patram answer for {prompt.key} (cache_only)")
        answer = self.inner.ask(image, prompt, max_tokens)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(_to_json(answer), ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        return answer
