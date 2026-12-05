# 빠른 시작

Docker만 있으면 10분 안에 샘플 문서로 질문까지 해 볼 수 있습니다.

## 준비물

- Docker와 Docker Compose (Docker Desktop이면 둘 다 들어 있습니다)
- LLM API 키 하나: [DeepSeek](https://platform.deepseek.com/) 또는 [Ollama Cloud](https://ollama.com/)
- 임베딩 API 키 하나: [OpenAI](https://platform.openai.com/) (기본값)

!!! tip "API 키 없이 돌리고 싶다면"
    로컬에 [Ollama](https://ollama.com/)를 설치해 LLM과 임베딩을 모두 로컬 모델로 쓸 수 있습니다. [설정 레퍼런스](configuration.md#llm)의 `OLLAMA_*` 항목을 참고하세요.

## 1. 내려받기

```bash
git clone https://github.com/nalutbae/mAI-Brain.git
cd mAI-Brain
cp .env.example .env
```

## 2. API 키 넣기

`.env`를 열어 다음 값을 채웁니다.

=== "DeepSeek + OpenAI 임베딩"

    ```dotenv
    LLM_PROVIDER=deepseek
    DEEPSEEK_API_KEY=sk-...

    EMBEDDING_PROVIDER=api
    OPENAI_API_KEY=sk-...

    ADMIN_PASSWORD=원하는-비밀번호
    ```

=== "Ollama Cloud + OpenAI 임베딩"

    ```dotenv
    LLM_PROVIDER=ollama-cloud
    OLLAMA_API_KEY=...

    EMBEDDING_PROVIDER=api
    OPENAI_API_KEY=sk-...

    ADMIN_PASSWORD=원하는-비밀번호
    ```

답변 언어를 바꾸려면 `RESPONSE_LANGUAGE=en`처럼 지정합니다. `auto`로 두면 질문과 같은 언어로 답합니다.

## 3. 실행하고 샘플 문서 올리기

```bash
make demo
```

`make demo`는 다음을 차례로 합니다.

1. Docker 이미지를 빌드하고 Qdrant, 백엔드, 프론트엔드를 띄웁니다. 첫 빌드는 몇 분 걸립니다.
2. 백엔드가 준비될 때까지 기다립니다.
3. 관리자로 로그인해 `examples/sample-docs/`의 샘플 문서 두 개를 올립니다.

`make`가 없다면 `./scripts/demo.sh`를 직접 실행해도 됩니다.

## 4. 질문하기

브라우저에서 <http://localhost:3000>을 열고 `admin` / `.env`에 넣은 비밀번호로 로그인합니다. 채팅 창에 다음처럼 물어보세요.

- `달빛 커피 환불 규정 알려줘`
- `How many remote days per week are allowed?`

답변 문장 끝의 `[[1]]` 같은 표시를 누르면 근거가 된 문서 조각을 볼 수 있습니다.

## 5. 내 문서로 바꾸기

- **문서 올리기**: 관리 화면 → 문서에서 파일을 끌어다 놓습니다. [문서 올리기와 인덱싱](guides/documents.md)
- **샘플 지우기**: 같은 화면에서 샘플 문서를 삭제합니다.
- **웹사이트에 붙이기**: [웹사이트에 챗봇 붙이기](guides/service-chatbot.md)

## 멈추기와 다시 시작

```bash
make down   # 중지 (데이터는 남습니다)
make up     # 다시 시작
make logs   # 백엔드 로그 보기
```

## 잘 안 될 때

| 증상 | 확인할 것 |
| --- | --- |
| 로그인이 안 됨 | `.env`의 `ADMIN_PASSWORD`. 비워 뒀다면 `docker compose logs backend \| grep "초기 관리자"`로 생성된 비밀번호 확인 |
| 답변 대신 오류 | LLM API 키와 `LLM_PROVIDER`. 관리 화면 → 설정 → 프로바이더에서 연결 테스트 |
| 문서가 "실패"로 표시 | 임베딩 API 키. 로그에서 `인덱싱 실패` 검색 |
| Linux에서 권한 오류 | [설치 가이드의 권한 항목](installation.md#linux에서-권한-오류가-날-때) |

더 많은 사례는 [문제 해결](operations/troubleshooting.md)을 보세요.
