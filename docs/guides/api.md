# 외부 API (v1)

다른 서비스나 백엔드에서 mAI-Brain 챗봇을 호출할 때는 API 키로 인증하는 `/api/v1`을 씁니다.

## API 키 만들기

관리 화면 → 설정 → API 키에서 키를 만듭니다. 평문 키는 만들 때 한 번만 보이니 바로 저장하세요. 키를 잃어버리면 "재발급"으로 새 키를 받고, 더 쓰지 않는 키는 비활성화합니다.

## 채팅

```
POST /api/v1/chat
X-API-Key: <키>
Content-Type: application/json
```

| 필드 | 타입 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `question` | string | (필수) | 질문 |
| `mode` | string | `fact` | `fact`, `summary`, `column`, `reasoning`, `creative` |
| `session_id` | string | | 이전 응답의 `session_id`를 넣으면 대화가 이어집니다 |
| `workspace_id` | string | | 특정 워크스페이스 문서만 검색 |
| `query_expansion` | string | | `multi_query`, `hyde`, `synonyms`, `auto`, `none` |
| `service_mode` | bool | `false` | `true`면 인용 표시 없이 상담원 말투로 답변 |

응답:

```json
{
  "answer": "환불은 구매 후 14일 이내에 가능합니다 [[1]].",
  "citations": [
    {"index": 1, "source": "dalbit-coffee-policy.md", "page": null, "text": "…", "score": 0.82}
  ],
  "mode": "fact",
  "session_id": "3f0c…"
}
```

=== "curl"

    ```bash
    curl -X POST https://chat.example.com/api/v1/chat \
      -H "X-API-Key: $MAI_API_KEY" \
      -H "Content-Type: application/json" \
      -d '{"question": "환불 규정 알려줘"}'
    ```

=== "Python"

    ```python
    import os, httpx

    resp = httpx.post(
        "https://chat.example.com/api/v1/chat",
        headers={"X-API-Key": os.environ["MAI_API_KEY"]},
        json={"question": "환불 규정 알려줘", "mode": "fact"},
        timeout=60,
    )
    resp.raise_for_status()
    print(resp.json()["answer"])
    ```

=== "JavaScript"

    ```js
    const resp = await fetch("https://chat.example.com/api/v1/chat", {
      method: "POST",
      headers: { "X-API-Key": process.env.MAI_API_KEY, "Content-Type": "application/json" },
      body: JSON.stringify({ question: "환불 규정 알려줘" }),
    });
    const { answer } = await resp.json();
    ```

!!! warning "키는 서버에서만"
    API 키를 브라우저 코드에 넣으면 누구나 볼 수 있습니다. 브라우저에서 직접 부르려면 [위젯](service-chatbot.md#위젯)을 쓰세요.

## 모드 목록

`GET /api/v1/modes`는 사용 가능한 모드와 표시 이름을 돌려줍니다.

## 스트리밍 (내부 API)

관리 UI와 SDK가 쓰는 `POST /api/chat/stream`은 Server-Sent Events로 토큰을 흘려보냅니다. 로그인 쿠키, 위젯 토큰, 또는 `PUBLIC_CHAT_ENABLED=true`일 때 익명으로 호출할 수 있습니다. 요청 본문은 v1과 같습니다.

| 이벤트 | 데이터 |
| --- | --- |
| `token` | `{"content": "토큰 조각"}` |
| `sources` | `{"sources": [...]}` |
| `citations` | `{"citations": [...]}` |
| `done` | `{"session_id": "..."}` |
| `error` | `{"error": "메시지"}` |

`done`이나 `error` 없이 연결이 끝나면 중간에 끊긴 것이니 오류로 처리하세요.

## 전체 API 레퍼런스

서버를 띄운 뒤 `http://localhost:3000/scalar`에서 모든 엔드포인트를 볼 수 있습니다. OpenAPI 스키마는 `/openapi.json`입니다.
