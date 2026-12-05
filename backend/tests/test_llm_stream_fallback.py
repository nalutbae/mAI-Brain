"""스트리밍 프로바이더 폴백 테스트"""

import asyncio

import pytest

from app.core import llm_stream


class _P:
    def __init__(self, name):
        self.provider = type("E", (), {"value": name})()

    def get_effective_base_url(self):
        return "http://x"


def _run(client, behaviours, monkeypatch):
    chain = [_P(n) for n in behaviours]
    monkeypatch.setattr(client, "_get_provider_chain", lambda: chain)
    monkeypatch.setattr(client, "_build_messages", lambda *a, **k: [])

    async def fake_stream(provider, messages, max_tokens):
        for item in behaviours[provider.provider.value]:
            if isinstance(item, Exception):
                raise item
            yield item

    monkeypatch.setattr(client, "_stream_provider", fake_stream)

    async def collect():
        return [c async for c in client.generate_answer_stream("q", [], llm_stream.ChatMode.FACT)]

    return asyncio.run(collect())


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("app.core.llm.LLMClient._build_context", lambda self, c: "")
    monkeypatch.setattr("app.core.llm.LLMClient._build_user_prompt", lambda self, *a, **k: "")
    return llm_stream.LLMStreamClient.__new__(llm_stream.LLMStreamClient)


def test_empty_provider_falls_back(client, monkeypatch):
    assert _run(client, {"a": [], "b": ["hi"]}, monkeypatch) == ["hi"]


def test_error_before_output_falls_back(client, monkeypatch):
    assert _run(client, {"a": [RuntimeError("down")], "b": ["ok"]}, monkeypatch) == ["ok"]


def test_error_after_output_does_not_append_other_provider(client, monkeypatch):
    with pytest.raises(RuntimeError, match="중간에 끊겼"):
        _run(client, {"a": ["par", RuntimeError("cut")], "b": ["full answer"]}, monkeypatch)
