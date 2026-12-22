"""4G: a natural-language-inference (NLI) model for the Verifier's `support` signal.

NLI asks one question: does the premise (the cited passages) entail the hypothesis (the answer)?
The model outputs three scores: contradiction, entailment, neutral. We keep P(entailment).
The old signal used a relevance model (MS MARCO), which says "these texts are about the same
thing", not "this text proves that one". Runs locally on onnxruntime, no API call.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from functools import lru_cache
from typing import Any

MAX_TOKENS = 512


class NliModel:
    def __init__(self, repo: str, onnx_file: str = "onnx/model_quantized.onnx") -> None:
        # Heavy packages are imported here so importing trustdesk stays fast.
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        self.session = ort.InferenceSession(
            hf_hub_download(repo, onnx_file), providers=["CPUExecutionProvider"]
        )
        self.tokenizer = Tokenizer.from_file(hf_hub_download(repo, "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=MAX_TOKENS, strategy="only_first")
        with open(hf_hub_download(repo, "config.json"), encoding="utf-8") as f:
            labels = json.load(f)["id2label"]
        self.entail = int(next(i for i, name in labels.items() if name.lower() == "entailment"))
        self.inputs = {i.name for i in self.session.get_inputs()}

    def entailment(self, premise: str, hypothesis: str) -> float:
        """P(premise entails hypothesis), 0 to 1. Long premises are cut to fit the model."""
        import numpy as np

        enc = self.tokenizer.encode(premise, hypothesis)
        feed: dict[str, Any] = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
        }
        if "token_type_ids" in self.inputs:
            feed["token_type_ids"] = np.array([enc.type_ids], dtype=np.int64)
        logits = [float(x) for x in self.session.run(None, feed)[0][0]]
        top = max(logits)
        exps = [math.exp(x - top) for x in logits]  # softmax, shifted for numeric stability
        return exps[self.entail] / sum(exps)


@lru_cache(maxsize=2)
def load_model(repo: str) -> NliModel:
    return NliModel(repo)


def nli_support(answer_text: str, cited: Sequence[str], model: NliModel) -> float:
    """Entailment of the answer by all its cited passages read together (0 if none or empty)."""
    if not answer_text.strip() or not cited:
        return 0.0
    return round(model.entailment("\n\n".join(cited), answer_text), 4)
