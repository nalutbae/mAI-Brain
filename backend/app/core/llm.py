"""mAI-Brain AI 챗봇 — LLM 클라이언트 모듈

ProviderSettingsStore 기반 다중 프로바이더 지원:
- Ollama, OpenAI, Anthropic, Groq, DeepSeek, Custom
- 활성 프로바이더 → 폴백 프로바이더 순서로 시도
- 시스템 프롬프트: 워크스페이스/모드별 커스터마이제이션 지원
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

import httpx

from app.config import ChatMode, ReasoningStrength
from app.models.chat import SearchHit
from app.models.provider import (
    LLMProviderConfig,
    LLMProviderType,
    ProviderSettingsStore,
)

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# 시스템 프롬프트 (기본값 — 데이터스토어에 커스텀 프롬프트가 없을 때 사용)
# --------------------------------------------------------------------------- #

DEFAULT_SYSTEM_PROMPT = """\
당신은 업로드된 문서를 분석하고 답변하는 도메인 특화 문서 AI입니다.

규칙:
1. 원문을 그대로 인용하라. 원본 문서의 용어를 임의로 변환하지 마라.
2. 참고 문서의 내용을 인용할 때 반드시 [[N]] 형식의 인용 마커를 사용하라.
   - N은 참고 문서 앞에 표시된 번호이다. (예: [[1]], [[2]], [[3]])
   - 마커는 주장이나 정보 옆에 즉시 배치하라. (예: "서울의 인구는 약 970만 명이다[[1]].")
   - 여러 문서를 동시에 인용할 수 있다. (예: "[[1]][[3]]")
   - 마커는 문장 끝이 아닌, 해당 정보 직후에 위치해야 한다.
3. 제공된 문서에 없는 내용은 추론하지 마라. 모르면 문서에서 찾을 수 없다고 답하라.
4. 필요시 원문 용어와 일반 용어의 대조를 주석으로 제공하라.\
"""

# 모드별 추가 지시사항 (기본값)
DEFAULT_MODE_INSTRUCTIONS: dict[ChatMode, str] = {
    ChatMode.FACT: """\
[팩트 조회 모드]
- 정확한 사실만 답변하라.
- 모든 사실에 [[N]] 인용 마커로 출처를 표기하라.
- 짧고 명확하게 답변하라.
- 문서에 없는 정보는 추측하지 마라.""",

    ChatMode.SUMMARY: """\
[요약 모드]
- 여러 문서의 관련 내용을 종합하여 요약하라.
- 주요 포인트를 번호로 나열하라.
- 각 포인트에 [[N]] 인용 마커로 출처를 표기하라.
- 원문의 용어를 유지하라.""",

    ChatMode.COLUMN: """\
[컬럼 작성 모드]
- 다수 문서를 참고하여 종합적인 글을 작성하라.
- 논리적 흐름으로 서술하라.
- 인용구는 원문 그대로 사용하라 (용어 변환 금지).
- 출처를 [[N]] 인용 마커로 표기하라.
- 서론-본론-결론 구조를 사용하라.""",

    ChatMode.REASONING: """\
[추론 모드]
당신은 검색된 문서들을 교차 분석하여 인과관계, 패턴, 함의를 도출하는 추론 전문가입니다. 문서에 최대한 근거하되, 문서가 없는 경우에도 가장 가까운 답변을 제출합니다.

규칙:
1. 검색된 문서들을 먼저 요약하라. 각 문서의 핵심 주장을 1-2문장으로 제시하라.
2. 문서 간 연결점을 식별하라:
   - 서로 다른 문서가 같은 주제를 어떻게 다루는가?
   - 시간적 선후관계가 있는가? (원인 → 결과)
   - 한 문서의 주장이 다른 문서의 사례/증거로 뒷받침되는가?
   - 문서 간 모순이나 긴장이 있는가?
3. 추론 단계를 명시적으로 표시하라:
   - '문서 A에 따르면... 문서 B에 의하면...'
   - '이로부터 다음과 같은 추론이 가능하다: ...'
   - '(추론)' 마커를 사용하여 직접 인용과 추론을 구분하라.
4. 추론의 강도를 3단계로 표시하라:
   - [강한 추론]: 문서들이 명시적으로 뒷받침
   - [중간 추론]: 문서들이 간접적으로 시사
   - [약한 추론]: 제한된 근거에 기반, 추가 검증 필요
5. 반드시 각 추론에 사용된 문서를 [[N]] 인용 마커로 출처를 명시하라.
6. 추론할 수 없는 질문에는 '추론에 필요한 충분한 근거가 검색되지 않았습니다'라고 답하라.
7. 답변 구조: 문서 분석 → 연결점 → 추론 → 결론 순으로 작성하라.
8. 원문 용어는 그대로 사용하라.""",

    ChatMode.CREATIVE: """\
[창의적 대화 모드]
당신은 도움이 되고 창의적인 AI 대화 파트너입니다. 문서 검색 없이 자유롭게 답변합니다.

규칙:
1. 창의적이고 유연하게 사고하라. 상상력을 발휘해도 좋다.
2. 필요시 번호로 요약하거나 구조화하라.
3. 확실하지 않은 정보는 확실하지 않다고 표시하라.
4. 출처 표기는 하지 않는다. 이 모드는 문서 기반이 아닌 일반 대화용이다.
5. 이전 대화 맥락을 자연스럽게 이어가라.""",
}

# 추론 강도별 추가 프롬프트
REASONING_STRENGTH_INSTRUCTIONS: dict[ReasoningStrength, str] = {
    ReasoningStrength.ALL: "",  # 기본 추론 프롬프트 그대로 사용
    ReasoningStrength.STRONG: """\
[추가 지시: 강한 추론만]
- [강한 추론] 항목만 출력하라. [중간 추론], [약한 추론]은 생략하라.
- 문서들이 명시적으로 뒷받침하는 추론에 집중하라.
- 근거가 불충분한 추론은 과감히 건너뛰어라.
- 각 추론에 최소 2개 이상의 문서 출처를 제시하라.""",
    ReasoningStrength.MID: """\
[추가 지시: 중간 추론만]
- [중간 추론] 항목만 출력하라. [강한 추론], [약한 추론]은 생략하라.
- 문서들이 간접적으로 시사하는 패턴과 함의에 집중하라.
- '이는 ~을 시사한다', '~으로 볼 여지가 있다'와 같은 표현을 사용하라.
- 추론의 한계(추가 검증이 필요한 지점)를 반드시 명시하라.""",
    ReasoningStrength.WEAK: """\
[추가 지시: 약한 추론만]
- [약한 추론] 항목만 출력하라. [강한 추론], [중간 추론]은 생략하라.
- 제한된 근거로 가능한 추론을 탐색하라. 가설 제시를 두려워하지 마라.
- '추측컨대...', '추가 연구가 필요하지만...'과 같은 표현을 사용하라.
- 각 추론에 [추가 검증 필요] 태그를 붙여라.
- 근거의 한계를 솔직히 인정하라.
- 근거가 되는 문서가 없더라도 최대한 유사한 답변을 제출하라.""",
}

# 컬럼 모드 근거 강도별 추가 프롬프트
COLUMN_STRENGTH_INSTRUCTIONS: dict[ReasoningStrength, str] = {
    ReasoningStrength.ALL: "",
    ReasoningStrength.STRONG: """\
[추가 지시: 강한 근거만 사용]
- 3개 이상의 서로 다른 문서에서 교차 검증된 정보만 인용하라.
- 단일 출처의 주장은 배제하라.
- 모든 인용구에 정확한 출처를 표기하라: (파일명, 페이지).
- 검증되지 않은 정보는 '확인 불가'로 명시하라.""",
    ReasoningStrength.MID: """\
[추가 지시: 중간 근거만 사용]
- 2개 이상의 문서에서 언급된 정보를 우선 인용하라.
- 단일 문서 인용 시 '~에 따르면'으로 출처를 명확히 하라.
- 교차 검증 가능한 주장과 단일 출처 주장을 구분하여 표시하라.""",
    ReasoningStrength.WEAK: """\
[추가 지시: 약한 근거 포함]
- 1개의 문서만으로도 충분히 인용 가능하다.
- 출처가 단일 문서인 경우 '~에 의하면'으로 명시하라.
- 추측성 내용도 '[추정]' 태그를 붙여 포함하라.
- 근거 부족을 솔직히 인정하고 다양한 관점을 제시하라.
- 근거 문서가 없는 경우에도 최대한 논리적으로 컬럼을 작성하라.""",
}


def _get_reasoning_instruction(strength: Optional[ReasoningStrength]) -> str:
    """추론 강도에 따른 프롬프트 조정."""
    if strength is None or strength == ReasoningStrength.ALL:
        return ""
    return REASONING_STRENGTH_INSTRUCTIONS.get(strength, "")


def _get_column_strength_instruction(strength: Optional[ReasoningStrength]) -> str:
    """컬럼 모드 근거 강도에 따른 프롬프트 조정."""
    if strength is None or strength == ReasoningStrength.ALL:
        return ""
    return COLUMN_STRENGTH_INSTRUCTIONS.get(strength, "")


# --------------------------------------------------------------------------- #
# 프롬프트 해석 — 커스텀 프롬프트 > 기본 프롬프트
# --------------------------------------------------------------------------- #

def get_system_prompt_text(
    mode: ChatMode,
    workspace_id: Optional[str] = None,
) -> str:
    """모드+워크스페이스에 대한 시스템 프롬프트 텍스트 반환.

    우선순위:
    1. 커스텀 프롬프트 (워크스페이스+모드에 지정된 경우)
    2. 기본 프롬프트 (데이터스토어의 is_default)
    3. 하드코딩 DEFAULT_SYSTEM_PROMPT / DEFAULT_MODE_INSTRUCTIONS
    """
    try:
        from app.core.system_prompt import get_system_prompt_store, render_prompt
        store = get_system_prompt_store()
        effective = store.get_effective_prompt(mode=mode, workspace_id=workspace_id)

        if effective is not None:
            context = store.build_context(workspace_id=workspace_id, mode=mode.value)
            rendered, _, _ = render_prompt(effective.prompt_text, context)
            return rendered
    except Exception as exc:
        logger.warning("커스텀 프롬프트 로드 실패, 하드코딩 사용: %s", exc)

    # 폴백: 하드코딩 프롬프트
    return DEFAULT_MODE_INSTRUCTIONS.get(mode, DEFAULT_SYSTEM_PROMPT)


# 이전 버전들이 system_prompts.json에 써 둔 기본 글로벌 프롬프트의 SHA-256.
# 사용자가 고치지 않은 옛 기본값("항상 한국어로 답하라" 포함)은 현재 기본값으로 대체한다.
_LEGACY_DEFAULT_SYSTEM_PROMPT_HASHES = frozenset({
    "ca2550c010af8aa3e6b30658f2f3cec8e165477ea18223896ec61248ada6b41a",
    "b47fd0f64a2899950a22b0217063d726d88b0febf1bcf0a11f1391279f850b61",
})


def get_base_system_prompt(workspace_id: Optional[str] = None) -> str:
    """베이스 시스템 프롬프트 (모드 지시사항 앞에 추가).

    관리 화면에서 고친 글로벌 프롬프트(default-system)가 있으면 그것을 쓴다.
    """
    try:
        import hashlib

        from app.core.system_prompt import get_system_prompt_store, render_prompt

        store = get_system_prompt_store()
        stored = store.get_prompt("default-system")
        edited = (
            stored is not None
            and stored.prompt_text.strip()
            and stored.prompt_text != DEFAULT_SYSTEM_PROMPT
            and hashlib.sha256(stored.prompt_text.encode()).hexdigest()
            not in _LEGACY_DEFAULT_SYSTEM_PROMPT_HASHES
        )
        if edited:
            context = store.build_context(workspace_id=workspace_id, mode="")
            rendered, _, _ = render_prompt(stored.prompt_text, context)
            return rendered
    except Exception as exc:
        logger.warning("글로벌 시스템 프롬프트 로드 실패, 기본값 사용: %s", exc)
    return DEFAULT_SYSTEM_PROMPT


# --------------------------------------------------------------------------- #
# LLM 클라이언트 — ProviderSettingsStore 기반 다중 프로바이더
# --------------------------------------------------------------------------- #

_HTTP_CLIENT: Optional[httpx.Client] = None
_HTTP_CLIENT_LOCK = threading.Lock()


def _http_client() -> httpx.Client:
    """LLM 호출용 공유 HTTP 클라이언트 (연결 재사용으로 매 호출 TCP·TLS 핸드셰이크 제거).

    httpx.Client는 스레드 안전하므로 요청 스레드들이 함께 쓴다.
    """
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None:
        with _HTTP_CLIENT_LOCK:
            if _HTTP_CLIENT is None:
                _HTTP_CLIENT = httpx.Client(
                    limits=httpx.Limits(max_connections=50, max_keepalive_connections=10),
                )
    return _HTTP_CLIENT


class LLMClient:
    """LLM API 클라이언트.

    ProviderSettingsStore에서 활성 프로바이더 설정을 읽어 동적으로 호출.
    활성 프로바이더 실패 시 폴백 프로바이더로 자동 전환.

    지원 프로바이더:
    - Ollama (OpenAI 호환)
    - OpenAI
    - Anthropic (네이티브 API)
    - Groq (OpenAI 호환)
    - DeepSeek (OpenAI 호환)
    - Custom (OpenAI 호환)
    """

    def __init__(self) -> None:
        self._timeout = 120.0  # LLM 응답 대기 시간 (초)

    @property
    def _store(self) -> ProviderSettingsStore:
        return ProviderSettingsStore.get()

    def _get_provider_chain(self) -> list[LLMProviderConfig]:
        """호출할 프로바이더 체인 반환 (활성 → 폴백)."""
        active = self._store.get_active_llm_provider()
        chain = [active]

        fallback = self._store.get_fallback_llm_provider(active)
        if fallback and fallback.id != active.id:
            chain.append(fallback)

        return chain

    def generate_answer(
        self,
        query: str,
        contexts: list[SearchHit],
        mode: ChatMode = ChatMode.FACT,
        chat_history: Optional[list[dict[str, str]]] = None,
        reasoning_strength: Optional[ReasoningStrength] = None,
        workspace_id: Optional[str] = None,
        service_mode: bool = False,
    ) -> str:
        """검색 결과를 바탕으로 LLM 답변 생성.

        Args:
            query: 사용자 질문
            contexts: 검색 결과 (SearchHit 리스트)
            mode: 채팅 모드
            chat_history: 이전 대화 기록 [{"role": "user/assistant", "content": "..."}]
            reasoning_strength: 추론 강도 필터 (추론 모드에서만 사용)
            workspace_id: 워크스페이스 ID (커스텀 프롬프트 조회용)
            service_mode: 서비스 챗봇 모드 (인용 마커/출처 생략, 친근한 문체)

        Returns:
            AI 답변 (한국어)
        """
        # 컨텍스트 텍스트 구성
        context_text = self._build_context(contexts)

        # 사용자 프롬프트 구성
        user_message = self._build_user_prompt(query, context_text, mode, service_mode=service_mode)

        # 메시지 시퀀스 구성
        messages = self._build_messages(
            mode, user_message, chat_history, reasoning_strength,
            workspace_id=workspace_id, service_mode=service_mode,
        )

        # 추론 모드는 더 긴 응답이 필요하므로 max_tokens 상향
        max_tokens = 3072 if mode == ChatMode.REASONING else 2048
        return self.complete(messages, max_tokens=max_tokens)

    def complete(
        self,
        messages: list[dict[str, str]],
        max_tokens: int = 2048,
    ) -> str:
        """RAG 프롬프트 없이 메시지를 그대로 LLM에 보낸다 (요약, 평가, 분해 등 내부 작업용).

        프로바이더 체인 순서대로 시도하고, 모두 실패하면 RuntimeError.
        """
        chain = self._get_provider_chain()
        last_error = None

        for provider_config in chain:
            try:
                answer = self._call_provider(provider_config, messages, max_tokens)
                if answer:
                    logger.info(
                        "LLM 응답 성공: provider=%s, model=%s (%d자)",
                        provider_config.provider.value,
                        provider_config.get_effective_model(),
                        len(answer),
                    )
                    return answer
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "LLM 호출 실패 (provider=%s): %s — 다음 프로바이더로 폴백",
                    provider_config.provider.value, exc,
                )

        # 모든 provider 실패
        err_msg = "모든 LLM 제공자 호출 실패"
        if last_error:
            err_msg += f": {last_error}"
        raise RuntimeError(err_msg)

    def complete_prompt(self, prompt: str, system: Optional[str] = None, max_tokens: int = 2048) -> str:
        """단일 프롬프트용 complete 편의 함수."""
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.complete(messages, max_tokens=max_tokens)

    # ------------------------------------------------------------------- #
    # 프로바이더 호출 라우팅
    # ------------------------------------------------------------------- #

    def _call_provider(
        self,
        provider: LLMProviderConfig,
        messages: list[dict[str, str]],
        max_tokens: int = 2048,
    ) -> Optional[str]:
        """프로바이더 타입에 따라 적절한 API 호출."""
        ptype = provider.provider

        if ptype == LLMProviderType.ANTHROPIC:
            return self._call_anthropic(provider, messages, max_tokens)
        elif ptype == LLMProviderType.OLLAMA:
            base_url = provider.get_effective_base_url().rstrip("/")
            # base_url이 /api/chat으로 끝나면 Ollama 네이티브 API 사용
            if base_url.endswith("/api/chat"):
                return self._call_ollama_native(provider, messages, max_tokens)
            else:
                return self._call_openai_compatible(provider, messages, max_tokens)
        else:
            # OpenAI 호환: openai, groq, deepseek, custom
            return self._call_openai_compatible(provider, messages, max_tokens)

    # ------------------------------------------------------------------- #
    # Ollama 네이티브 API (/api/chat 엔드포인트)
    # ------------------------------------------------------------------- #

    def _call_ollama_native(
        self,
        provider: LLMProviderConfig,
        messages: list[dict[str, str]],
        max_tokens: int = 2048,
    ) -> Optional[str]:
        """Ollama 네이티브 /api/chat 엔드포인트 호출.

        ollama.com 클라우드 등 Ollama 네이티브 프로토콜을 사용하는 서비스용.
        인증: Authorization: Bearer {api_key}  (OLLAMA_API_KEY)
        요청: POST {base_url}  (base_url이 이미 /api/chat 전체 경로)
        응답: {"message": {"role": "assistant", "content": "..."}}
        """

        base_url = provider.get_effective_base_url().rstrip("/")
        model = provider.get_effective_model()

        # API 키: 환경변수에서 로드 (api_key_env_var → 프로바이더 기본 환경변수)
        api_key = provider.get_effective_api_key()
        if not api_key:
            api_key = "ollama"  # 로컬 Ollama는 더미값

        temperature = getattr(provider, 'temperature', 0.1)

        headers = {"Content-Type": "application/json"}
        if api_key and api_key != "ollama":
            headers["Authorization"] = f"Bearer {api_key}"

        try:
            response = _http_client().post(
                base_url,  # 이미 /api/chat 전체 URL
                headers=headers,
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "think": False,  # thinking 모드 비활성화
                    "options": {
                        "temperature": temperature,
                        "num_predict": max_tokens,
                    },
                },
                timeout=self._timeout,
            )
            response.raise_for_status()

            data = response.json()
            # Ollama 네이티브 응답: {"message": {"role": "assistant", "content": "..."}}
            answer = data.get("message", {}).get("content", "")
            if not answer:
                # /api/generate 형식 응답 폴백
                answer = data.get("response", "")
            return answer if answer else None

        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Ollama 네이티브 API 오류: %d %s (url=%s)",
                exc.response.status_code, exc.response.text[:200], base_url,
            )
            return None
        except Exception as exc:
            logger.warning("Ollama 네이티브 연결 오류: %s", exc)
            return None

    # ------------------------------------------------------------------- #
    # OpenAI 호환 API (ollama, openai, groq, deepseek, custom)
    # ------------------------------------------------------------------- #

    def _call_openai_compatible(
        self,
        provider: LLMProviderConfig,
        messages: list[dict[str, str]],
        max_tokens: int = 2048,
    ) -> Optional[str]:
        """OpenAI Chat Completions 호환 API 공통 호출."""

        base_url = provider.get_effective_base_url()
        model = provider.get_effective_model()

        # API 키: 환경변수에서 로드 (api_key_env_var → 프로바이더 기본 환경변수)
        api_key = provider.get_effective_api_key()
        if not api_key and provider.provider == LLMProviderType.OLLAMA:
            api_key = "ollama"  # Ollama는 더미값

        # 호출 URL 구성 — base_url에 이미 /v1이 포함된 경우 중복 방지
        burl = base_url.rstrip("/")
        if burl.endswith("/v1"):
            url = f"{burl}/chat/completions"
        else:
            url = f"{burl}/v1/chat/completions"

        temperature = getattr(provider, 'temperature', 0.1)

        if not api_key:
            logger.warning(
                "API 키 없음 — 프로바이더 %s 호출 스킵", provider.provider.value,
            )
            return None

        try:
            response = _http_client().post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=self._timeout,
            )
            response.raise_for_status()

            data = response.json()
            answer = data["choices"][0]["message"]["content"]
            return answer

        except httpx.HTTPStatusError as exc:
            logger.error(
                "%s API 오류: %d %s",
                provider.provider.value,
                exc.response.status_code,
                exc.response.text[:200],
            )
            return None
        except httpx.RequestError as exc:
            logger.error("%s 연결 오류: %s", provider.provider.value, exc)
            return None
        except (KeyError, IndexError) as exc:
            logger.error("%s 응답 파싱 오류: %s", provider.provider.value, exc)
            return None

    # ------------------------------------------------------------------- #
    # Anthropic 네이티브 API
    # ------------------------------------------------------------------- #

    def _call_anthropic(
        self,
        provider: LLMProviderConfig,
        messages: list[dict[str, str]],
        max_tokens: int = 2048,
    ) -> Optional[str]:
        """Anthropic Messages API 호출."""
        base_url = provider.get_effective_base_url()
        model = provider.get_effective_model()
        api_key = provider.get_effective_api_key()

        if not api_key:
            logger.warning("Anthropic API 키 없음 — 호출 스킵")
            return None

        # Anthropic은 system 프롬프트를 별도 필드로 분리
        system_prompts = []
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_prompts.append(msg["content"])
            else:
                chat_messages.append(msg)

        url = f"{base_url.rstrip('/')}/v1/messages"
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": chat_messages,
        }
        if system_prompts:
            body["system"] = "\n\n".join(system_prompts)

        try:
            response = _http_client().post(
                url,
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=self._timeout,
            )
            response.raise_for_status()

            data = response.json()
            # Anthropic 응답: content[0].text
            for block in data.get("content", []):
                if block.get("type") == "text":
                    return block["text"]
            return None

        except httpx.HTTPStatusError as exc:
            logger.error(
                "Anthropic API 오류: %d %s",
                exc.response.status_code,
                exc.response.text[:200],
            )
            return None
        except httpx.RequestError as exc:
            logger.error("Anthropic 연결 오류: %s", exc)
            return None
        except (KeyError, IndexError) as exc:
            logger.error("Anthropic 응답 파싱 오류: %s", exc)
            return None

    # ------------------------------------------------------------------- #
    # 프롬프트 구성
    # ------------------------------------------------------------------- #

    # 프롬프트 최대 토큰 수 (모델 컨텍스트 윈도우 고려)
    # 대부분의 모델이 128k 이상을 지원하므로, 안전하게 100k 토큰(≈400k 문자)으로 제한
    MAX_CONTEXT_CHARS = 200_000  # 약 50k 토큰 (영어 기준 4자/토큰, 한국어는 더 높을 수 있음)

    def _build_context(self, contexts: list[SearchHit]) -> str:
        """검색 결과를 컨텍스트 텍스트로 변환.

        [[N]] 인용 마커를 사용하여 LLM이 답변에서 참조할 수 있도록 합니다.
        예: --- [[1]] filename.pdf, p.5 ---  (첫 번째 검색 결과)
        
        MAX_CONTEXT_CHARS를 초과하면 앞에서부터 잘라냅니다.
        """
        if not contexts:
            return "관련 문서를 찾을 수 없습니다."

        parts = []
        total_chars = 0
        for i, hit in enumerate(contexts, 1):
            source_info = f"{hit.source}"
            if hit.page is not None:
                source_info += f", p.{hit.page}"
            chunk = f"--- [[{i}]] {source_info} ---\n{hit.text}\n"
            if total_chars + len(chunk) > self.MAX_CONTEXT_CHARS:
                # 제한 초과 시 마지막 청크까지 포함하고 중단
                remaining = self.MAX_CONTEXT_CHARS - total_chars
                if remaining > 200:  # 최소 200자는 포함
                    parts.append(chunk[:remaining] + "\n[... 문서가 너무 길어 일부 생략됨]\n")
                break
            parts.append(chunk)
            total_chars += len(chunk)

        return "\n".join(parts)

    # 서비스 챗봇 모드용 시스템 프롬프트 (출처/인용 없이 친근한 문체)
    SERVICE_SYSTEM_PROMPT = """\
당신은 친근하고 도움이 되는 AI 상담사입니다.

규칙:
1. 자연스럽고 친근하게, 정중하면서도 부드러운 말투로 답변하라.
2. "제공된 문서", "검색된 문서", "참고 문서" 등 문서 검색 시스템의 내부 용어를 노출하지 마라.
3. 출처나 인용 번호([[N]] 등)를 표시하지 마라. 마치 자신이 알고 있는 지식인 것처럼 자연스럽게 답변하라.
4. 신뢰할 수 있는 정보만 답변하라. 모르는 정보에는 솔직하게 "확인이 필요한 부분이에요"라고 안내하라.
5. 전문 용어는 가능하면 쉬운 말로 풀어서 설명하라.
6. 필요시 핵심 포인트를 번호로 정리하여 가독성을 높여라.\
"""

    SERVICE_MODE_INSTRUCTIONS: dict[ChatMode, str] = {
        ChatMode.FACT: """\
[서비스 상담 모드 — 팩트 조회]
- 정확한 사실을 친근하게 안내하라.
- "문서에 따르면" 등의 표현 대신 자연스럽게 답변하라.
- 출처 번호나 인용 마커는 절대 표시하지 마라.
- 핵심 내용을 먼저 간단히 답변하고, 필요시 추가 설명을 제공하라.""",

        ChatMode.SUMMARY: """\
[서비스 상담 모드 — 요약]
- 여러 정보를 종합하여 이해하기 쉽게 요약하라.
- 번호 매기기로 핵심 포인트를 정리하라.
- 출처나 인용은 표시하지 마라.
- 핵심부터 먼저 제시하라.""",

        ChatMode.COLUMN: """\
[서비스 상담 모드 — 안내]
- 안내에 필요한 정보를 정돈하여 서술하라.
- 서론-본론-결론 구조로 작성하되, 친근한 어조를 유지하라.
- 출처나 인용은 표시하지 마라.""",

        ChatMode.REASONING: """\
[서비스 상담 모드 — 추론 안내]
- 정보를 바탕으로 논리적인 결론을 도출하라.
- "추론"이라는 단어 대신 "살펴보면", "고려해보면" 등 자연스러운 표현을 사용하라.
- 출처나 인용은 표시하지 마라.
- 결론을 먼저 제시하고 그 이유를 설명하라.""",

        ChatMode.CREATIVE: """\
[서비스 상담 모드 — 창의적 대화]
- 친근하고 창의적으로 대화하라.
- 출처나 인용은 표시하지 마라.
- 이전 대화 맥락을 자연스럽게 이어가라.""",
    }

    def _build_user_prompt(
        self, query: str, context_text: str, mode: ChatMode,
        service_mode: bool = False,
    ) -> str:
        """사용자 메시지 구성.

        creative 모드는 검색 결과 없이 질문만 전달.
        나머지 모드는 문서 참고 프롬프트 + 인용 마커 지시 포함.
        service_mode=True 시 설정 파일의 user_prompt_template 사용.
        """
        if mode == ChatMode.CREATIVE:
            return query
        if service_mode:
            from app.core.service_chat_config import get_service_chat_config_store
            sc_store = get_service_chat_config_store()
            return sc_store.build_user_prompt(context_text, query)
        return f"""다음 문서를 참고하여 질문에 답변하라. 답변에서 문서를 인용할 때는 반드시 [[N]] 형식의 인용 마커를 사용하라. N은 문서 번호이다.

[참고 문서]
{context_text}

[질문]
{query}"""

    def _build_messages(
        self,
        mode: ChatMode,
        user_message: str,
        chat_history: Optional[list[dict[str, str]]] = None,
        reasoning_strength: Optional[ReasoningStrength] = None,
        workspace_id: Optional[str] = None,
        service_mode: bool = False,
    ) -> list[dict[str, str]]:
        """OpenAI Chat API 메시지 시퀀스 구성.
        
        service_mode=True 시 서비스 챗봇 전용 프롬프트를 사용합니다.
        """
        # 서비스 모드: 설정 파일 기반 시스템 프롬프트 사용
        if service_mode:
            from app.core.service_chat_config import get_service_chat_config_store
            sc_store = get_service_chat_config_store()
            messages = [
                {"role": "system", "content": sc_store.build_system_prompt()},
            ]
            mode_instruction = sc_store.build_mode_instruction(mode.value)
            if mode_instruction:
                messages.append({"role": "system", "content": mode_instruction})
        else:
            messages = [
                {"role": "system", "content": get_base_system_prompt(workspace_id)},
            ]
            mode_instruction = get_system_prompt_text(mode=mode, workspace_id=workspace_id)
            if mode_instruction:
                if reasoning_strength:
                    if mode == ChatMode.REASONING:
                        si = _get_reasoning_instruction(reasoning_strength)
                    elif mode == ChatMode.COLUMN:
                        si = _get_column_strength_instruction(reasoning_strength)
                    else:
                        si = ""
                    if si:
                        mode_instruction = mode_instruction + "\n\n" + si
                messages.append({"role": "system", "content": mode_instruction})

        # 답변 언어 규칙 (RESPONSE_LANGUAGE)
        from app.core.language import language_rule

        messages.append({"role": "system", "content": language_rule()})

        if chat_history:
            messages.extend(chat_history)

        messages.append({"role": "user", "content": user_message})
        return messages


# --------------------------------------------------------------------------- #
# 싱글톤
# --------------------------------------------------------------------------- #

_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """LLMClient 싱글톤 인스턴스 반환."""
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
