"""설정 가능한 동의어 사전 테스트"""

import json
from unittest.mock import patch

import pytest

from app.config import Settings
from app.core import query_expansion as qe


@pytest.fixture
def use_synonyms(monkeypatch):
    def _apply(value: str):
        monkeypatch.setattr(
            "app.config.get_settings", lambda: Settings(query_synonyms_file=value)
        )
        qe.get_synonym_dictionary.cache_clear()

    yield _apply
    qe.get_synonym_dictionary.cache_clear()


def _expander():
    with patch.object(qe, "get_llm_client"):
        return qe.QueryExpander()


def test_default_dictionary_is_builtin(use_synonyms):
    use_synonyms("")
    d = qe.get_synonym_dictionary()
    assert d.terms is qe.DEFAULT_SYNONYM_DICT
    assert d.pattern.search("계약 해지 조건")


def test_custom_file(use_synonyms, tmp_path):
    f = tmp_path / "syn.json"
    f.write_text(json.dumps({"refund": ["reimbursement"]}))
    use_synonyms(str(f))
    exp = _expander()
    assert exp._detect_strategy("how do I get a refund") == qe.QueryExpansionStrategy.SYNONYMS
    result = exp.expand_query("how do I get a refund", qe.QueryExpansionStrategy.SYNONYMS)
    assert result.expanded_queries == ["how do I get a refund", "how do I get a reimbursement"]


def test_none_disables(use_synonyms):
    use_synonyms("none")
    exp = _expander()
    assert qe.get_synonym_dictionary().terms == {}
    assert exp._detect_strategy("계약 해지 조건을 알려줘") == qe.QueryExpansionStrategy.MULTI_QUERY


def test_bad_file_disables(use_synonyms, tmp_path):
    use_synonyms(str(tmp_path / "missing.json"))
    assert qe.get_synonym_dictionary().pattern is None


def test_legacy_strategy_name():
    assert qe.QueryExpansionStrategy("korean_synonyms") is qe.QueryExpansionStrategy.SYNONYMS
