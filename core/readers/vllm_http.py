"""`vllm_http`: Patram 1.5 on vLLM through the SSH tunnel (BRD 10.1, 10.2).

Talks the OpenAI chat format and sends the page image as base64. Temperature 0, and
asks for token log-probabilities so each value gets a `min_prob` (BRD 6.4).
"""

from __future__ import annotations

import base64
import math
import time

import httpx

from core.readers.base import Prompt, ReaderBackend, ReaderError, ReaderUnavailable
from core.schema import ReaderAnswer, TokenProb

HEALTH_TIMEOUT = 5.0


def _mime(image: bytes) -> str:
    return "image/jpeg" if image.startswith(b"\xff\xd8\xff") else "image/png"


def build_request(image: bytes, prompt: Prompt, max_tokens: int, model: str) -> dict:
    data_url = f"data:{_mime(image)};base64,{base64.b64encode(image).decode('ascii')}"
    return {
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "logprobs": True,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": data_url}},
                {"type": "text", "text": prompt.text},
            ],
        }],
    }


def parse_response(body: dict, seconds: float, model: str) -> ReaderAnswer:
    try:
        choice = body["choices"][0]
        text = choice["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise ReaderError("Patram returned an answer in an unknown format") from exc
    content = ((choice.get("logprobs") or {}).get("content")) or None
    tokens = None
    if content:
        tokens = tuple(TokenProb(t.get("token", ""), math.exp(float(t.get("logprob", 0.0))))
                       for t in content)
    return ReaderAnswer(text=text, tokens=tokens, seconds=seconds,
                        model_name=body.get("model", model))


class VllmHttpReader(ReaderBackend):
    name = "vllm_http"

    def __init__(self, base_url: str, model: str, timeout_seconds: float,
                 client: httpx.Client | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout_seconds
        self._client = client or httpx.Client()

    def is_reachable(self) -> bool:
        try:
            resp = self._client.get(f"{self.base_url}/models", timeout=HEALTH_TIMEOUT)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        started = time.monotonic()
        try:
            resp = self._client.post(f"{self.base_url}/chat/completions",
                                     json=build_request(image, prompt, max_tokens, self.model),
                                     timeout=self.timeout)
        except httpx.ConnectError as exc:
            raise ReaderUnavailable("Patram is not reachable. Check the server and the "
                                    "tunnel.") from exc
        except httpx.HTTPError as exc:
            raise ReaderError(f"Patram call failed: {exc.__class__.__name__}") from exc
        if resp.status_code != 200:
            raise ReaderError(f"Patram answered with HTTP {resp.status_code}")
        try:
            body = resp.json()
        except ValueError as exc:
            raise ReaderError("Patram returned text that is not JSON") from exc
        return parse_response(body, time.monotonic() - started, self.model)
