"""LLMClient.complete 폴백과 에이전트 러너 테스트"""

import asyncio

import pytest

from app.core import agent_runner
from app.core.llm import LLMClient


class _P:
    def __init__(self, name):
        self.provider = type("E", (), {"value": name})()

    def get_effective_model(self):
        return "m"


def _client(monkeypatch, answers):
    client = LLMClient.__new__(LLMClient)
    monkeypatch.setattr(client, "_get_provider_chain", lambda: [_P(n) for n in answers])

    def call(provider, messages, max_tokens):
        value = answers[provider.provider.value]
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(client, "_call_provider", call)
    return client


def test_complete_falls_back_on_error_and_empty(monkeypatch):
    client = _client(monkeypatch, {"a": RuntimeError("down"), "b": "", "c": "ok"})
    assert client.complete_prompt("hi") == "ok"


def test_complete_raises_when_all_fail(monkeypatch):
    client = _client(monkeypatch, {"a": None})
    with pytest.raises(RuntimeError):
        client.complete([{"role": "user", "content": "x"}])


def test_agent_runner_direct_answer(monkeypatch):
    client = _client(monkeypatch, {"a": "직접 답변입니다."})
    monkeypatch.setattr(agent_runner, "get_llm_client", lambda: client)
    result = asyncio.run(agent_runner.run_agent("안녕"))
    assert result.answer == "직접 답변입니다."
