"""언어 공통 문장 분할기 테스트"""

from app.utils.text import split_choson_sentences, split_sentences


def test_english_sentences():
    assert split_sentences("Hello world. How are you? Fine!") == [
        "Hello world.",
        "How are you?",
        "Fine!",
    ]


def test_numbers_and_lists_not_split():
    text = "Pi is 3.14 roughly. 1. First item"
    assert split_sentences(text) == ["Pi is 3.14 roughly.", "1. First item"]


def test_korean_with_and_without_period():
    text = "회의를 시작합니다 안건은 두 가지입니다. 첫째는 예산이다.둘째는 일정이다."
    assert split_sentences(text) == [
        "회의를 시작합니다",
        "안건은 두 가지입니다.",
        "첫째는 예산이다.",
        "둘째는 일정이다.",
    ]


def test_korean_bare_da_not_split():
    assert split_sentences("우리는 다 같이 갔다.") == ["우리는 다 같이 갔다."]


def test_cjk_punctuation():
    assert split_sentences("今日は晴れです。明日は雨です。") == ["今日は晴れです。", "明日は雨です。"]


def test_quote_after_period():
    assert split_sentences('He said "stop." Then left.') == ['He said "stop."', "Then left."]


def test_empty_and_alias():
    assert split_sentences("") == []
    assert split_choson_sentences is split_sentences
