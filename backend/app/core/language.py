"""mAI-Brain — 응답 언어 설정

RESPONSE_LANGUAGE 설정값에 따라 LLM에 줄 언어 규칙을 만든다.
프롬프트 본문에는 언어를 고정하지 않고, 메시지를 만들 때 이 규칙을 덧붙인다.

값:
- "auto": 사용자 질문과 같은 언어로 답변
- 언어 코드("ko", "en", "ja" 등) 또는 언어 이름("Deutsch" 등)
"""

from app.config import get_settings

LANGUAGE_NAMES = {
    "ko": "한국어 (Korean)",
    "en": "English",
    "ja": "日本語 (Japanese)",
    "zh": "中文 (Chinese)",
    "es": "Español (Spanish)",
    "fr": "Français (French)",
    "de": "Deutsch (German)",
    "vi": "Tiếng Việt (Vietnamese)",
}


def response_language() -> str:
    """설정된 응답 언어 코드(또는 이름). 비어 있으면 "auto"."""
    return (get_settings().response_language or "auto").strip()


def language_rule() -> str:
    """시스템 메시지에 덧붙일 언어 규칙."""
    lang = response_language()
    if lang.lower() == "auto":
        return (
            "[답변 언어] 사용자의 질문과 같은 언어로 답변하라. "
            "문서를 인용할 때는 원문 언어와 용어를 그대로 유지하라."
        )
    name = LANGUAGE_NAMES.get(lang.lower(), lang)
    return (
        f"[답변 언어] 모든 답변은 {name}로 작성하라. "
        "문서를 인용할 때는 원문 언어와 용어를 그대로 유지하라."
    )
