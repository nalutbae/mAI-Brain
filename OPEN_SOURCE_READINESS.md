# mai-brain 오픈소스 공개 준비: 개선 사항 정리

작성일: 2026-12-05

## 요약

mai-brain은 기능 범위가 넓어 오픈소스 RAG 프레임워크로서 경쟁력이 있습니다. 다만 지금 상태로 공개하면 보안 사고와 저장소 신뢰도 문제가 생길 수 있습니다. 공개 전에 반드시 처리할 항목은 다섯 가지입니다.

1. **백엔드 API 대부분이 인증 없이 열려 있습니다.** 라우터 21개 중 `auth`, `api_keys`, `admin_users`, `v1` 4개만 인증 의존성을 씁니다. 문서 삭제, 설정 변경, 프롬프트 수정은 누구나 호출할 수 있습니다.
2. **업로드 파일명에 경로 조작(path traversal) 취약점이 있습니다.** `documents.py`가 `file.filename`을 검증 없이 경로에 붙입니다.
3. **운영·개발 데이터와 개인 경로가 커밋되어 있습니다.** 실제 피드백 대화, 테스트 워크스페이스, 개발자 로컬 절대경로가 든 패치 스크립트가 있습니다.
4. **LICENSE 파일이 없습니다.** README에는 MIT라고 적혀 있지만 법적 효력이 있는 파일이 없습니다.
5. **CI와 기여 가이드가 없습니다.** 외부 기여를 받을 기본 장치가 없습니다.

시크릿 유출은 확인되지 않았습니다. `.env`는 이력에 한 번도 커밋되지 않았고 `.env.example`에는 플레이스홀더만 있습니다. 그래도 공개 직전에 gitleaks 같은 도구로 전체 이력을 한 번 더 검사하는 것이 좋습니다.

## 프로젝트 개요

mai-brain은 문서 수집부터 질의·생성, 관리 UI, 임베드용 위젯까지 갖춘 풀스택 RAG 애플리케이션입니다. 백엔드는 FastAPI(Python 3.11, 약 22,000줄), 프론트엔드는 Next.js 16·React 19, 기본 벡터DB는 Qdrant이고 Docker Compose로 배포합니다.

```mermaid
flowchart TB
    UI["Next.js 관리 UI·채팅"] --> R
    W["웹 위젯·JS SDK"] --> R
    EXT["외부 앱 (v1 API·API 키)"] --> R

    subgraph BE["FastAPI 백엔드"]
        R["⚠ API 라우터 21개 중 인증을 거치는 것은 4개<br/>(auth·api_keys·admin_users·v1)"]
        R --> ING["문서 수집<br/>파서: PDF·EPUB·TXT, 선택 DOCX·HWP·XLSX·HTML<br/>OCR: tesseract(kor), 선택 surya<br/>청커 프로필 · kiwipiepy 형태소 분석<br/>임베딩: OpenAI·Ollama·Jina·Cohere·bge-m3"]
        R --> Q["질의·생성<br/>쿼리 확장 → 하이브리드 검색 → 리랭커<br/>LLM: DeepSeek·Ollama·OpenAI 호환 + 폴백<br/>인용 파싱 · 교차 추론 · 에이전트 도구<br/>평가 · 피드백 · 지식그래프 · 워크스페이스"]
    end

    ING -- "청크·벡터 저장" --> VDB["⚠ VectorDBProvider<br/>구현: Qdrant(기본) · Chroma · PGVector<br/>워크스페이스·지식그래프 모듈은 이 계층을 건너뛰고 Qdrant 직접 호출"]
    Q -- "검색" --> VDB
    Q -- "설정·세션" --> FS["파일 저장소<br/>JSON: 프롬프트·세션·피드백 등<br/>SQLite: users.db"]
```

⚠ 표시한 두 곳이 공개 전에 손볼 구조적 약점입니다. 하나는 인증을 거치지 않는 API 라우터이고, 다른 하나는 벡터DB 추상화를 우회하는 모듈입니다.

경쟁력 있는 기능도 많습니다. 다중 LLM·임베딩 프로바이더와 폴백, 하이브리드 검색과 리랭커, 청킹 프로필, 지식그래프, 교차 추론, RAG 평가, 워크스페이스별 컬렉션, API 키 기반 외부 API, 웹 위젯 SDK가 있습니다. 공개 문서에서 이 기능들을 앞세우면 다른 RAG 프로젝트와 차별점이 분명해집니다.

## 보안·민감정보

공개 전에 가장 먼저 처리해야 할 영역입니다. 저장소가 공개되면 공격자가 코드를 읽고 기본 설정으로 띄운 인스턴스를 노릴 수 있습니다.

| 항목 | 위치 | 문제 | 조치 |
| --- | --- | --- | --- |
| API 인증 부재 | `backend/app/main.py`, `app/api/*.py` | documents, settings, prompts, workspaces, sessions, evaluation 등 17개 라우터에 인증 의존성이 없음. 프론트엔드 `middleware.ts`는 쿠키 존재 여부만 확인 | 라우터 등록 시 `dependencies=[Depends(get_current_user)]` 일괄 적용, 관리 API는 관리자 역할 검사. 공개가 필요한 위젯·서비스챗만 명시적으로 예외 |
| 업로드 경로 조작 | `app/api/documents.py:73-74` | `upload_dir / file.filename`을 그대로 사용해 `../` 포함 파일명으로 임의 경로에 쓰기 가능 | `Path(filename).name`으로 정규화, 확장자 허용 목록, 파일 크기 제한, 저장 경로가 upload_dir 아래인지 확인 |
| 기본 관리자 계정 | `.env.example` | `ADMIN_PASSWORD=admin`, `JWT_SECRET` 기본값 사용 시 그대로 기동 | 기본값이면 기동 실패 또는 최초 실행 시 랜덤 비밀번호 생성 후 로그 출력 |
| 에이전트 도구 | `core/agent_tools/save_file.py`, `web_search.py` | LLM이 파일 저장과 외부 요청을 실행. 프롬프트 인젝션 시 디스크 쓰기·SSRF 위험 | 저장 경로 고정·파일명 정규화, 외부 요청 도메인 제한, 도구별 활성화 설정 |
| 개발 모드 배포 | `docker-compose.yml` | `--reload`, 소스 볼륨 마운트, Qdrant 6333/6334 포트 외부 노출 | 운영용 compose와 개발용 override 분리, Qdrant는 내부 네트워크만 |
| CORS | `app/main.py:86` | `allow_credentials=True`와 `allow_methods/headers=["*"]` 조합 | 환경변수로 origin 지정, 문서에 운영 설정 안내 |

### 저장소에서 지울 파일

- `_chat_api_patch.py`, `backend/_chat_api_patch.py`, `backend/app/api/_patch_chat.py`, `PATCH_CHAT.txt`: 일회성 패치 스크립트. 개발자의 로컬 절대경로가 들어 있음
- `backend/app/api/_test.txt`, `backend/app/core/_vectordb_patch_abstract.txt`, 빈 파일 `backend/app/api/chat2.py`
- `backend/data/feedback/feedbacks.json`: 실제 사용 중 생긴 세션 ID와 답변이 들어 있음
- `backend/data/workspaces/workspaces.json`: 테스트 데이터(설명 "라라라")와 내부 문서 ID
- `backend/data/provider_settings.json`: `.gitignore`에는 `data/provider_settings.json`으로 적혀 있어 실제 경로(`backend/data/`)와 맞지 않아 추적되고 있음
- `docs/mAI-Brain_소개.pptx`: 내부 소개 자료. 공개해도 되는지 확인 필요
- `frontend/CLAUDE.md`, `frontend/AGENTS.md`: AI 코딩 도구용 메모. 유지한다면 루트로 옮기고 목적을 밝힐 것

데이터 파일은 `*.example.json` 형태의 깨끗한 시드 파일로 바꾸고, 첫 실행 때 런타임 파일을 만들도록 바꿉니다. 이미 커밋된 피드백 데이터는 이력에도 남아 있으므로, 공개 시점에 이력을 정리하거나(git filter-repo) 새 저장소로 스쿼시해 공개하는 방법을 권합니다.

## 범용성

추상화 계층은 이미 있지만 실제 코드가 그것을 우회하는 곳이 많습니다. "범용 프레임워크"라는 약속을 지키려면 우회 경로를 막고 한국어 전제를 설정으로 빼야 합니다.

- **벡터DB 추상화 우회**: `core/vectordb.py`에 `VectorDBProvider`와 Qdrant·Chroma·PGVector 구현이 있지만, 이를 쓰는 곳은 `ingestion/indexer.py`뿐입니다. `core/kg_store.py`, `core/workspace.py`, `api/workspace.py`, `api/knowledge_graph.py`, `main.py`는 Qdrant 클라이언트를 직접 부릅니다. Chroma나 PGVector를 고르면 이 기능들이 동작하지 않습니다.
- **한국어 고정**: 시스템 프롬프트에 "항상 한국어로 답변하라"가 박혀 있습니다(`llm.py`, `agent_runner.py`, `query_expansion.py`, `cross_reasoner.py`). 형태소 분석기 kiwipiepy와 `tesseract-ocr-kor`가 기본 의존성입니다. 응답 언어와 토크나이저를 설정 항목으로 빼고, 언어별 기능은 optional extra로 옮깁니다.
- **UI 다국어 미지원**: 프론트엔드 문자열이 한국어로 하드코딩되어 있습니다. next-intl 같은 i18n 구조를 도입하고 최소 영어·한국어를 제공합니다.
- **특정 서비스용 기능 섞임**: 서비스 챗봇, 위젯, SDK 데모, 음성 입출력이 코어와 같은 층위에 있습니다. 코어(수집·검색·생성)와 애드온(위젯, 서비스챗, 지식그래프, 에이전트)을 디렉터리와 의존성 수준에서 나누면 범용성이 분명해집니다.
- **기본값 불일치**: `.env.example`은 `LLM_PROVIDER=deepseek`, `docker-compose.yml`은 `ollama-cloud`, `config.py`의 기본 모델은 `glm-5.1`입니다. 기본 경로 하나를 정하고 세 곳을 맞춥니다.
- **설정 저장소가 JSON 파일**: 프롬프트, 워크스페이스, 피드백, 세션, 위젯 설정이 각자 JSON 파일에 저장됩니다. 동시 쓰기에 안전하지 않고 다중 인스턴스 배포가 불가능합니다. 저장소 인터페이스를 하나 두고 SQLite(기본)와 Postgres(선택) 구현을 제공하는 방향을 권합니다.
- **확장 지점 문서화**: 새 LLM, 임베딩, 파서, 청킹 전략, 에이전트 도구를 추가하는 방법이 코드에만 있습니다. 엔트리포인트 기반 플러그인 등록이나 최소한 "새 프로바이더 추가하기" 가이드가 필요합니다.

## 코드 품질·테스트·CI

백엔드는 약 22,000줄(Python)이지만 테스트는 4개 파일뿐이고 린터·타입 검사·CI가 없습니다. 외부 기여자가 PR을 안전하게 보낼 수 있게 하려면 자동 검증이 먼저 갖춰져야 합니다.

- **중복 코드**: `app/agent/`와 `app/core/agent_tools/`에 같은 역할의 `tools.py`·`registry.py`·`base.py`가 두 벌 있습니다(`tools.py`는 둘 다 291줄). `chatbot_sdk/maibot-sdk.js`와 `frontend/public/sdk/maibot-sdk.js`는 내용이 같습니다. 한쪽을 원본으로 정하고 다른 쪽은 빌드 단계에서 복사합니다.
- **에이전트 라우터 미등록**: `app/api/agent.py`는 `main.py`에 등록되지 않았습니다. 쓰지 않는 코드라면 지우고, 쓸 코드라면 등록과 테스트를 함께 추가합니다.
- **오류 처리**: `except Exception`이 100곳, `print(`이 14곳입니다. 구체적인 예외로 좁히고 `logging`으로 통일합니다.
- **큰 모듈**: `vectordb.py`(988줄), `documents.py`(814줄), `parser.py`(723줄), `llm.py`(716줄)는 구현체·책임별로 나눌 만합니다.
- **의존성 정리**: `pytest`가 런타임 의존성에도 들어 있습니다. `FlagEmbedding`·`sentence-transformers`(로컬 임베딩용, 수 GB)가 기본 의존성이라 API 임베딩만 쓰는 사용자도 설치해야 합니다. 둘 다 extra로 옮깁니다.
- **버전 불일치**: `pyproject.toml`은 0.1.0, `main.py`의 `/` 응답은 0.2.0입니다. 버전을 한 곳에서 관리합니다.
- **테스트**: 현재 테스트는 Qdrant 실서버나 LLM 키가 필요한 통합 테스트 성격입니다. 청커, 파서, 인용 파서, 인증, 업로드 검증 같은 순수 로직에 단위 테스트를 추가하고 외부 호출은 mock 처리합니다.
- **CI(GitHub Actions)**: 백엔드는 ruff(lint+format), mypy 또는 pyright, pytest를 돌리고, 프론트엔드는 `eslint`, `tsc --noEmit`, `next build`를 돌립니다. Docker 이미지 빌드도 CI에서 확인합니다.
- **보안 자동화**: Dependabot(pip, npm, docker, actions), gitleaks 시크릿 스캔, CodeQL을 켭니다.
- **pre-commit**: ruff, prettier, 시크릿 스캔 훅을 `.pre-commit-config.yaml`로 제공합니다.

## 문서화

README는 실제 기능의 일부만 설명하고, 안내 내용 중 일부가 코드와 맞지 않습니다. 처음 온 사용자가 10분 안에 첫 질문까지 가는 경로를 문서로 보장해야 합니다.

**README에서 고칠 부분**

- 접속 포트: README는 `localhost:3001`이라고 하지만 compose 기본값은 `FRONTEND_PORT=3000`입니다.
- 아키텍처: "벡터DB 검색 → LLM" 한 줄뿐입니다. 하이브리드 검색, 쿼리 확장, 리랭커, 지식그래프, 교차 추론, 평가, 워크스페이스, 에이전트, 위젯·SDK, v1 외부 API가 빠져 있습니다.
- 지원 형식: "PDF, EPUB, TXT"만 적혀 있지만 `doc-parsers` extra로 DOCX, HWP(olefile), XLSX, HTML도 처리합니다.
- 영어 README가 없습니다. 영어 `README.md`를 기본으로 두고 `README.ko.md`를 함께 두는 구성이 일반적입니다.
- 배지(라이선스, CI, 버전), 스크린샷이나 데모 GIF, 다른 RAG 프레임워크와의 차별점 한 단락을 추가합니다.

**새로 만들 문서** (`docs/` 아래)

- 설치 가이드: Docker, 로컬 개발(uv, npm), GPU·로컬 임베딩, 완전 오프라인(Ollama) 구성
- 설정 레퍼런스: 모든 환경변수의 의미, 기본값, 필수 여부를 표 하나로
- 아키텍처 문서: 수집·검색·생성 파이프라인과 모듈 구조
- API 레퍼런스: `/scalar`로 자동 생성되는 문서를 안내하고, v1 외부 API와 API 키 발급 절차 설명
- 확장 가이드: 새 LLM·임베딩·벡터DB·파서·에이전트 도구 추가 방법
- 위젯·SDK 임베드 가이드: `chatbot_sdk/README.md` 내용을 문서 사이트로 통합
- 운영 가이드: 백업, 업그레이드, 보안 설정 체크리스트
- 문서 사이트: MkDocs Material이나 Docusaurus로 GitHub Pages에 배포

코드 주석과 docstring이 한국어로 되어 있습니다. 해외 기여자를 받으려면 공개 API(추상 클래스, 설정 모델)의 docstring부터 영어로 바꾸는 것을 권합니다.

## 라이선스·거버넌스·커뮤니티 파일

현재 루트에는 README만 있고 아래 파일은 모두 없습니다. 저작권자(회사인지 개인인지)를 먼저 정해야 LICENSE와 저작권 고지를 쓸 수 있습니다.

| 파일 | 내용 | 우선순위 |
| --- | --- | --- |
| `LICENSE` | MIT 전문과 저작권자. 특허 조항이 필요하면 Apache-2.0 검토 | 필수 |
| `THIRD_PARTY_NOTICES` | 의존성 라이선스 확인 결과. PyMuPDF는 AGPL-3.0이라 MIT 배포물과 함께 제공할 때 조건이 생김. surya-ocr는 GPL 계열로 알려져 있어 실제 라이선스 확인 필요 | 필수 |
| `CONTRIBUTING.md` | 개발 환경 구성, 브랜치·커밋 규칙(현재 Conventional Commits 사용 중), 테스트 실행, PR 절차 | 필수 |
| `SECURITY.md` | 취약점 비공개 제보 채널과 대응 기한 | 필수 |
| `CODE_OF_CONDUCT.md` | Contributor Covenant 2.1 | 권장 |
| `.github/ISSUE_TEMPLATE/`, `PULL_REQUEST_TEMPLATE.md` | 버그·기능 요청 양식, PR 체크리스트 | 권장 |
| `CHANGELOG.md` | Keep a Changelog 형식, SemVer 태그와 연동 | 권장 |
| `CODEOWNERS` | 리뷰 담당자 자동 지정 | 선택 |

PyMuPDF 라이선스는 특히 중요합니다. 기본 의존성에 들어 있어 Docker 이미지를 배포하면 AGPL 조건이 적용될 수 있습니다. pypdf나 pdfplumber로 바꾸거나 PDF 파서를 extra로 분리하는 방안을 검토하세요. 최종 판단은 법무 검토를 거치는 것이 좋습니다.

프로젝트 이름도 확인이 필요합니다. 코드에는 `mAI-Brain`, `mai-brain`, `maibot`이 섞여 있고 Dockerfile 주석은 "범용 AI 챗봇"입니다. 공개 전에 이름 하나를 정하고 PyPI·npm·GitHub 이름과 상표 충돌을 확인하세요.

## 배포·패키징·DX

`docker compose up` 한 번으로 뜨는 점은 장점입니다. 다만 재현성과 이미지 크기, 처음 실행하는 사용자의 경험에서 고칠 점이 있습니다.

- **이미지 버전 고정**: `qdrant/qdrant:latest`, `ghcr.io/astral-sh/uv:latest`를 특정 태그나 digest로 고정합니다.
- **릴리스 이미지 배포**: GitHub Actions로 GHCR에 backend·frontend 이미지를 태그별로 발행하고, 사용자가 빌드 없이 `docker compose pull`로 시작하게 합니다.
- **이미지 변형**: 로컬 임베딩(torch 포함)과 OCR이 들어간 full 이미지, API 전용 slim 이미지를 나눕니다. 다단계 빌드로 build-essential을 최종 이미지에서 뺍니다. 현재는 같은 단계에서 purge해 레이어 크기가 줄지 않습니다.
- **비루트 실행**: 백엔드 컨테이너가 root로 돌고 HuggingFace 캐시도 `/root` 아래에 있습니다. 전용 사용자를 만듭니다.
- **운영/개발 compose 분리**: 기본 `docker-compose.yml`은 운영 기준(소스 마운트·`--reload` 없음, 헬스체크 포함)으로 두고 개발용은 `compose.dev.yml`로 둡니다.
- **데이터 경로 통일**: 업로드는 루트 `data/uploads`, 설정·세션은 `backend/data`에 있습니다. 런타임 데이터를 하나의 볼륨 경로로 모으면 백업과 `.gitignore` 관리가 단순해집니다.
- **첫 실행 경험**: 샘플 문서 두세 개와 데모 워크스페이스를 함께 넣고, `make demo` 같은 한 줄 명령을 제공합니다. API 키 없이 Ollama만으로 도는 완전 로컬 프로필도 있으면 진입 장벽이 크게 낮아집니다.
- **라이브러리로서의 사용**: 현재는 애플리케이션 형태입니다. "프레임워크"로 내세우려면 수집·검색 코어를 `pip install`로 가져다 쓸 수 있게 패키지 경계를 나누는 것을 장기 과제로 둡니다.
- **챗봇 SDK**: `maibot-sdk.js`를 npm 패키지와 CDN 경로로 배포하고 버전을 붙입니다.
- **헬스체크와 관측**: `/health`가 Qdrant·LLM 연결 상태를 포함하게 하고, `core/metrics.py`를 Prometheus 엔드포인트로 노출합니다.

## 우선순위 체크리스트

진행 상황(2026-12-05): 1단계 코드·문서 작업과 2단계 대부분을 마쳤습니다. 남은 것은 이력 스캔·정리와 의존성 라이선스 검토입니다. 기본 LLM 프로바이더 불일치(`.env.example`, compose, `config.py`)는 범용성 작업에서 함께 정리합니다.

1단계를 끝내기 전에는 저장소를 공개하지 않는 것을 권합니다. 2단계는 첫 공개 릴리스(v0.x)와 함께, 3단계는 공개 후 커뮤니티 반응을 보며 진행합니다.

### 1단계: 공개 전 필수

- [x] 모든 관리·데이터 API에 인증 적용, 공개 엔드포인트는 목록으로 명시
- [x] 업로드 파일명 정규화, 확장자·크기 제한
- [x] 기본 관리자 비밀번호·JWT 시크릿으로는 기동하지 않도록 변경
- [x] 패치 스크립트, 빈 파일, 테스트 텍스트 파일 삭제
- [x] `backend/data/*.json`을 예시 파일로 교체하고 `.gitignore` 경로 수정
- [x] 소개 pptx 공개 여부 결정
- [ ] gitleaks로 전체 이력 스캔, 이력 정리 또는 새 저장소로 스쿼시
- [x] 저작권자 결정, `LICENSE` 추가
- [ ] PyMuPDF·surya-ocr 라이선스 검토
- [x] `SECURITY.md`, `CONTRIBUTING.md` 추가
- [x] README 오류 수정(포트, 지원 형식, 기본 LLM 프로바이더)

### 2단계: 첫 릴리스와 함께

- [x] GitHub Actions CI(lint, 타입 검사, 테스트, 빌드)와 Dependabot
- [x] 중복 모듈(`agent/` 대 `core/agent_tools/`, SDK 사본) 정리, 미등록 라우터 정리
- [x] 기존 테스트 복구(121개 통과), 보안 테스트 추가
- [ ] 청커·파서·인용 파서 단위 테스트 추가
- [x] 운영용/개발용 compose 분리, 이미지 버전 고정, 비루트 실행
- [x] 로컬 임베딩·pytest를 extra로 분리하고 slim 이미지 제공
- [x] 영어 README, 설치·설정 레퍼런스 문서
- [ ] README용 스크린샷·데모 GIF
- [x] 샘플 문서와 한 줄 데모 명령
- [x] 버전 단일화, CHANGELOG, GHCR 이미지 릴리스 자동화

2단계 작업 중 발견해 고친 버그: 에이전트 `save_file` 임의 경로 쓰기, 교차 추론 JSON 파싱과 신뢰도 계산, PGVector upsert `NameError`, Chroma·PGVector 설정 필드 누락. 프론트엔드 eslint는 기존 위반 4개 규칙(`no-explicit-any`, `set-state-in-effect`, `immutability`, `no-unescaped-entities`, 총 61건)을 경고로 낮춰 두었으며 점진적으로 고쳐야 합니다.

### 3단계: 공개 후

- [x] 모든 벡터DB 접근을 `VectorDBProvider`로 통일 (지식그래프는 Qdrant 전용, 그 밖에서는 501)
- [x] 응답 언어(`RESPONSE_LANGUAGE`)·문장 분할기·동의어 사전(`QUERY_SYNONYMS_FILE`) 설정화
- [ ] 프론트엔드 i18n (38개 파일, 한국어 문자열 약 4천 개)
- [x] 워크스페이스 컬렉션이 비어 있는 문제: 할당 시 벡터 복사, 해제·재인덱싱·삭제 동기화, `/sync` 엔드포인트
- [ ] JSON 파일 저장소를 SQLite/Postgres 저장소 인터페이스로 전환
- [ ] 코어와 애드온 분리, 플러그인 등록 구조와 확장 가이드
- [ ] 문서 사이트, SDK npm 배포, Prometheus 메트릭
