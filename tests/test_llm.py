"""Tests for llm.py: local-only mode (phase 5, G8)."""

import pytest

from trustdesk.config import LlmCfg
from trustdesk.llm import LocalOnlyError, complete_json


def test_local_only_refuses_api_models_before_any_request() -> None:
    cfg = LlmCfg(local_only=True)
    with pytest.raises(LocalOnlyError, match=r"refusing .gemini/gemini-3\.5-flash-lite."):
        complete_json("gemini/gemini-3.5-flash-lite", "system", "user", {}, cfg)


def test_local_only_lets_ollama_models_through(monkeypatch: pytest.MonkeyPatch) -> None:
    from trustdesk import llm

    calls: list[str] = []

    def fake_ollama(model: str, *args: object) -> llm.LlmResult:
        calls.append(model)
        return llm.LlmResult(content="{}", model=model, seconds=0.0)

    monkeypatch.setattr(llm, "_ollama", fake_ollama)
    complete_json("ollama/qwen3:4b", "system", "user", {}, LlmCfg(local_only=True))
    assert calls == ["qwen3:4b"]
