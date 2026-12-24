"""Reader backends. Only modules in this package may call Patram (BRD 14.3, rule 4)."""

from __future__ import annotations

from pathlib import Path

from core import config
from core.readers.base import Prompt, ReaderBackend, ReaderError, ReaderUnavailable
from core.readers.cache import CachedReader

BACKENDS = ("vllm_http", "transformers_local", "cache_only", "mock")
CACHE_DIR = config.ROOT / "cache"


def make_reader(name: str | None = None, cache_dir: Path | None = None) -> ReaderBackend:
    """The backend named by READER_BACKEND. Real backends are wrapped in the answer cache."""
    env = config.load_env()
    name = name or env.reader_backend
    cache_dir = cache_dir or CACHE_DIR
    if name == "mock":
        from core.readers.mock import MockReader

        return MockReader()
    if name == "cache_only":
        from core.readers.cache_only import make_cache_only

        return make_cache_only(cache_dir, env.patram_model)
    if name == "vllm_http":
        from core.readers.vllm_http import VllmHttpReader

        timeout = config.load_settings().patram.timeout_seconds
        inner: ReaderBackend = VllmHttpReader(env.patram_base_url, env.patram_model, timeout)
        return CachedReader(inner, cache_dir, env.patram_model)
    if name == "transformers_local":
        from core.readers.transformers_local import TransformersLocalReader

        local = TransformersLocalReader()
        return CachedReader(local, cache_dir, local.model_name)
    raise ValueError(f"unknown READER_BACKEND {name!r}; use one of {', '.join(BACKENDS)}")


__all__ = ["BACKENDS", "Prompt", "ReaderBackend", "ReaderError", "ReaderUnavailable",
           "make_reader"]
