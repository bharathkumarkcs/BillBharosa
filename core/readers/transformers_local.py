"""`transformers_local`: Patram 1.5 inside a Kaggle or Colab notebook (BRD 10.4).

torch and transformers are imported only when this backend is created, because the
laptop does not have them. NOT TESTED on this laptop: see HANDOFF.md (pending P7).
Before the first real run, compare with `examples/` in the model folder and adjust
`_generate` to the model card's exact chat format.
"""

from __future__ import annotations

import io
import time
from typing import Any

from core.readers.base import Prompt, ReaderBackend, ReaderError
from core.schema import ReaderAnswer, TokenProb

DEFAULT_MODEL_ID = "bharatgenai/Patram1.5-7B"


class TransformersLocalReader(ReaderBackend):
    name = "transformers_local"

    def __init__(self, model_path: str = DEFAULT_MODEL_ID) -> None:
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForImageTextToText, AutoProcessor
        except ImportError as exc:
            raise ReaderError("transformers_local needs torch and transformers; use it only "
                              "in a GPU notebook") from exc
        self._processor = AutoProcessor.from_pretrained(model_path, trust_remote_code=True)
        self._model = AutoModelForImageTextToText.from_pretrained(
            model_path, trust_remote_code=True, device_map="auto", torch_dtype="auto")
        self.model_name = model_path

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        from PIL import Image

        started = time.monotonic()
        with Image.open(io.BytesIO(image)) as img:
            text, tokens = self._generate(img.convert("RGB"), prompt.text, max_tokens)
        return ReaderAnswer(text=text, tokens=tokens, seconds=time.monotonic() - started,
                            model_name=self.model_name)

    def _generate(self, img: Any, prompt_text: str, max_tokens: int
                  ) -> tuple[str, tuple[TokenProb, ...]]:
        import torch

        messages = [{"role": "user", "content": [{"type": "image"},
                                                 {"type": "text", "text": prompt_text}]}]
        chat = self._processor.apply_chat_template(messages, add_generation_prompt=True)
        inputs = self._processor(images=img, text=chat, return_tensors="pt").to(
            self._model.device)
        with torch.no_grad():
            out = self._model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                                       output_scores=True, return_dict_in_generate=True)
        new_ids = out.sequences[0, inputs["input_ids"].shape[1]:]
        tokens = []
        for step, token_id in enumerate(new_ids):
            prob = torch.softmax(out.scores[step][0].float(), dim=-1)[token_id].item()
            piece = self._processor.tokenizer.decode([int(token_id)], skip_special_tokens=True)
            tokens.append(TokenProb(piece, prob))
        text = self._processor.tokenizer.decode(new_ids, skip_special_tokens=True)
        return text, tuple(tokens)
