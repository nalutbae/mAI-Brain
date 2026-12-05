# 웹사이트에 챗봇 붙이기

방문자용 상담 챗봇을 다른 웹사이트에 띄우는 방법은 두 가지입니다.

| 방법 | 특징 |
| --- | --- |
| **JS SDK** (`maibot-sdk.js`) | 스크립트 한 줄. 플로팅 버튼과 팝업 채팅창, FAQ 카드, 빠른 답변 버튼 |
| **위젯** (iframe) | 관리 화면에서 위젯을 만들고 삽입 코드를 복사. 허용 origin과 익명 토큰으로 접근 제한 |

## JS SDK

`</body>` 앞에 다음 한 줄을 넣습니다.

```html
<script src="https://chat.example.com/sdk/maibot-sdk.js"
        data-api-base="https://chat.example.com"></script>
```

mAI-Brain과 같은 도메인에서 서비스한다면 `data-api-base`는 생략합니다. 위치나 색상을 바꾸려면 직접 초기화합니다.

```html
<script src="/sdk/maibot-sdk.js"></script>
<script>
  MaibotSDK.init({ apiBase: "https://chat.example.com", position: "left", primaryColor: "#0f766e" });
</script>
```

| 메서드 | 설명 |
| --- | --- |
| `MaibotSDK.open()` / `close()` / `toggle()` | 채팅창 열기·닫기 |
| `MaibotSDK.destroy()` | SDK 제거 |

!!! warning "익명 채팅 허용 필요"
    SDK는 로그인 없이 `/api/chat/stream`을 호출하므로 `PUBLIC_CHAT_ENABLED=true`(기본값)여야 합니다. 이 값을 끄면 SDK 답변이 오류로 표시됩니다. 접근을 제한해야 한다면 위젯 방식을 쓰세요.

다른 도메인에 붙일 때는 `CORS_ORIGINS`에 그 사이트 주소를 추가해야 합니다.

```dotenv
CORS_ORIGINS=["https://www.example.com"]
```

## 문구·FAQ·브랜딩

챗봇 이름, 색상, 인사말, FAQ 카드, 빠른 답변 버튼, 서비스용 시스템 프롬프트는 `backend/data/service_chat_config.json`에서 바꿉니다. 첫 실행 때 `service_chat_config.example.json`을 복사해 만들어지며, 관리 화면 → 서비스 챗봇에서도 고칠 수 있습니다. 특정 워크스페이스 문서만 쓰게 하려면 `workspace`에 워크스페이스 ID를 넣습니다.

전체 필드 설명은 [SDK README](https://github.com/nalutbae/mAI-Brain/blob/main/chatbot_sdk/README.md)에 있습니다.

## 위젯

1. 관리 화면 → 위젯에서 새 위젯을 만듭니다.
2. **허용 origin**에 챗봇을 붙일 사이트 주소를 넣습니다(예: `https://www.example.com`).
3. 삽입 코드를 복사해 사이트에 붙입니다.

위젯은 열릴 때 `/api/widget/{id}/token`에서 짧은 수명의 익명 토큰을 받아 채팅합니다. 허용되지 않은 origin에서는 토큰이 발급되지 않으므로, `PUBLIC_CHAT_ENABLED=false`로 두고 위젯으로만 공개할 수 있습니다.
