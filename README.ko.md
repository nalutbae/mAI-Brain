# mAI-Brain

[English](README.md) | **한국어**

**도메인 특화 RAG 챗봇 프레임워크** — 문서와 설정만으로 업무용 AI 챗봇을 만들고, 웹사이트에 붙일 수 있습니다.

## 주요 기능

- **문서 수집**: PDF, EPUB, TXT, MD, CSV 기본 지원. `doc-parsers` extra로 DOCX, DOC, HWP, XLSX, XLS, 웹 URL 지원. 스캔 문서 OCR(tesseract, surya)
- **검색**: dense + sparse 하이브리드 검색, 쿼리 확장, bge 리랭커, 청킹 프로필
- **답변 생성**: 5가지 모드(팩트 조회, 요약, 컬럼 작성, 추론, 창작), 인용 표시, 세션 기반 대화
- **교차 추론**: 질문을 하위 질문으로 나눠 여러 문서를 비교하고 일치·모순을 정리
- **지식그래프**: 문서에서 개체와 관계를 추출해 탐색
- **워크스페이스**: 문서 묶음별 컬렉션과 시스템 프롬프트
- **평가와 피드백**: 질의응답 세트로 RAG 품질 측정, 답변 피드백 수집
- **에이전트 도구**: 웹 검색, 문서 요약, 차트, 파일 저장
- **임베드**: 웹 위젯과 JS SDK로 외부 사이트에 서비스 챗봇 삽입, API 키 기반 `/api/v1`
- **멀티 프로바이더**: LLM(DeepSeek, Ollama, OpenAI 호환)과 임베딩(OpenAI, Jina, Cohere, Ollama, bge-m3)을 관리자 화면에서 전환, 폴백 지원
- **벡터 DB**: Qdrant(기본), Chroma, PGVector

## 아키텍처

```mermaid
flowchart LR
    UI[Next.js 관리 UI·채팅] --> API
    W[웹 위젯·JS SDK] --> API
    EXT[외부 앱 /api/v1] --> API
    subgraph API[FastAPI 백엔드]
        ING[문서 수집<br/>파서·OCR·청킹·임베딩]
        Q[질의·생성<br/>쿼리 확장·하이브리드 검색·리랭커·LLM]
    end
    ING --> VDB[(Qdrant / Chroma / PGVector)]
    Q --> VDB
    Q --> LLM[LLM 프로바이더]
```

| 구성요소 | 기술 |
|----------|------|
| 프론트엔드 | Next.js 16 (정적 빌드) + nginx |
| 백엔드 | FastAPI, Python 3.11+ |
| 벡터 DB | Qdrant (기본), Chroma, PGVector |
| 배포 | Docker Compose |

## 빠른 시작

```bash
cp .env.example .env      # LLM·임베딩 API 키 입력
ADMIN_PASSWORD=원하는비밀번호 make demo
```

`make demo`는 스택을 띄우고 `examples/sample-docs`의 샘플 문서를 업로드합니다. `http://localhost:3000`에서 관리자 계정으로 로그인해 "달빛 커피 환불 규정 알려줘"처럼 질문해 보세요.

샘플 없이 실행만 하려면 `make up`(또는 `docker compose up -d --build`)을 사용하고, 문서는 관리자 화면에서 올립니다.

자세한 내용은 [문서 사이트](https://nalutbae.github.io/mAI-Brain/)를 보세요: [빠른 시작](docs/quickstart.md) · [설치](docs/installation.md) · [설정 레퍼런스](docs/configuration.md) · [운영 체크리스트](docs/operations/deployment.md)

## 접근 제어

| 경로 | 접근 |
|------|------|
| `/api/chat`, `/api/chat/stream` | 로그인 사용자, 위젯 토큰, 또는 `PUBLIC_CHAT_ENABLED=true`일 때 익명 |
| `/api/service-chat/config` (GET), `/api/widget/{id}/token` | 공개 |
| 세션·컨텍스트(본인 세션만, 관리자는 전체), 피드백 제출, 음성, 교차추론, 에이전트 파일 | 로그인 사용자 |
| 피드백 조회·통계 | 관리자 |
| 문서, 워크스페이스, 청킹, 평가, 지식그래프, 설정, 프롬프트 | 조회는 로그인 사용자, 변경은 관리자 |
| 위젯 관리, API 키, 사용자 관리 | 관리자 |
| `/api/v1/*` | `X-API-Key` 헤더 |

API 문서는 실행 후 `http://localhost:3000/scalar`에서 볼 수 있습니다.

## 기여와 보안

- 기여 방법: [CONTRIBUTING.md](CONTRIBUTING.md)
- 보안 취약점 제보와 운영 체크리스트: [SECURITY.md](SECURITY.md)
- 변경 이력: [CHANGELOG.md](CHANGELOG.md)

## 라이선스

[MIT](LICENSE)
