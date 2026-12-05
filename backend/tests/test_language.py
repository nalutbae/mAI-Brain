"""응답 언어 설정(RESPONSE_LANGUAGE) 테스트."""

from unittest.mock import patch

import pytest

from app.config import ChatMode, get_settings


@pytest.fixture
def set_language():
    settings = get_settings()
    original = settings.response_language

    def _set(value: str) -> None:
        settings.response_language = value

    yield _set
    settings.response_language = original


def test_language_rule_named_language(set_language):
    from app.core.language import language_rule

    set_language("en")
    assert "English" in language_rule()


def test_language_rule_auto(set_language):
    from app.core.language import language_rule

    set_language("auto")
    assert "같은 언어" in language_rule()


def test_language_rule_custom_name(set_language):
    from app.core.language import language_rule

    set_language("Deutsch")
    assert "Deutsch" in language_rule()


def test_build_messages_includes_language_rule(set_language):
    from app.core.llm import LLMClient

    set_language("en")
    with patch("app.core.llm.get_base_system_prompt", return_value="base"), patch(
        "app.core.llm.get_system_prompt_text", return_value="mode"
    ):
        messages = LLMClient()._build_messages(ChatMode.FACT, "question")
    system_texts = [m["content"] for m in messages if m["role"] == "system"]
    assert any("English" in t for t in system_texts)
    assert messages[-1] == {"role": "user", "content": "question"}


def test_default_prompts_do_not_pin_korean():
    """기본 프롬프트에 응답 언어를 고정하는 문장이 없어야 한다 (언어 규칙이 따로 붙는다)."""
    from app.core import agent_runner, cross_reasoner, llm

    texts = [llm.DEFAULT_SYSTEM_PROMPT, llm.LLMClient.SERVICE_SYSTEM_PROMPT, agent_runner.AGENT_SYSTEM_PROMPT,
             agent_runner.FINAL_RESPONSE_PROMPT, cross_reasoner.SYNTHESIS_PROMPT]
    texts += list(llm.DEFAULT_MODE_INSTRUCTIONS.values())
    for text in texts:
        assert "한국어로" not in text



def test_base_prompt_uses_edited_global_prompt(monkeypatch):
    from app.core import llm
    from app.core import system_prompt as sp

    class _Stored:
        prompt_text = "회사 규정만 근거로 답하라."

    class _Store:
        def get_prompt(self, pid):
            return _Stored() if pid == "default-system" else None

        def build_context(self, **kw):
            return {}

    monkeypatch.setattr(sp, "get_system_prompt_store", lambda: _Store())
    assert llm.get_base_system_prompt() == "회사 규정만 근거로 답하라."

    _Stored.prompt_text = llm.DEFAULT_SYSTEM_PROMPT
    assert llm.get_base_system_prompt() == llm.DEFAULT_SYSTEM_PROMPT
