# 아키텍처

## 구성

```mermaid
flowchart LR
    B[브라우저] --> N[nginx<br/>정적 프론트엔드]
    N -- /api --> F[FastAPI 백엔드]
    S[외부 사이트 SDK·위젯] --> N
    X[외부 서버 /api/v1] --> N
    F --> V[(Qdrant / Chroma / PGVector)]
    F --> L[LLM API]
    F --> E[임베딩 API 또는 로컬 bge-m3]
    F --> D[(backend/data<br/>SQLite·JSON)]
```

프론트엔드는 Next.js 정적 빌드를 nginx가 서빙하고, `/api`, `/scalar`, `/openapi.json`을 백엔드로 프록시합니다. 그래서 브라우저 입장에서는 한 origin입니다.

## 백엔드 디렉토리

| 경로 | 역할 |
| --- | --- |
| `app/main.py` | 앱 생성, 라우터 등록, 접근 제어 의존성 |
| `app/api/` | HTTP 엔드포인트 (라우터당 파일 하나) |
| `app/ingestion/` | 파싱(`parser.py`), 청킹(`chunker.py`), 인덱싱(`indexer.py`) |
| `app/core/search.py` | 하이브리드 검색, 리랭킹, 워크스페이스 범위 |
| `app/core/llm.py`, `llm_stream.py` | 프롬프트 구성, 프로바이더 호출과 폴백, 스트리밍 |
| `app/core/vectordb.py` | `VectorDBProvider` 인터페이스와 Qdrant·Chroma·PGVector 구현 |
| `app/core/embedding.py` | 임베딩 프로바이더 |
| `app/core/workspace.py` | 워크스페이스와 컬렉션 동기화 |
| `app/core/agent_tools/` | `@agent` 모드 도구 |
| `app/models/` | Pydantic 모델과 파일 기반 저장소 |

## 질문 처리 흐름

1. `POST /api/chat/stream` → 접근 확인(`require_chat_access`)
2. 세션 기록과 고정 문서 불러오기
3. (선택) 쿼리 확장 → 질문 변형 목록
4. 임베딩 → 벡터 DB 하이브리드 검색(dense + sparse, RRF) → 리랭커
5. 모드별 프롬프트 + 언어 규칙 + 검색 조각으로 메시지 구성
6. LLM 스트리밍. 실패하면 다음 프로바이더로 폴백
7. 인용 파싱, 세션 저장, `done` 이벤트

## 확장 지점

| 바꾸고 싶은 것 | 위치 |
| --- | --- |
| 벡터 DB 추가 | `VectorDBProvider`를 구현하고 `get_vector_db()`에 등록 |
| 파일 형식 추가 | `parser.py`에 추출 함수, `indexer.SUPPORTED_EXTENSIONS`에 확장자 |
| 에이전트 도구 추가 | `BaseAgentTool`을 상속해 `agent_tools/registry.py`에 등록 |
| 청킹 방식 추가 | `chunker_profiles.py`의 `ChunkingStrategy` |
| LLM 프로바이더 | OpenAI 호환이면 관리 화면에서 추가. 아니면 `llm.py`에 호출 함수 |
