# Changelog

이 프로젝트의 주요 변경 사항을 기록합니다.
형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를, 버전은 [Semantic Versioning](https://semver.org/lang/ko/)을 따릅니다.

## [Unreleased]

### Added

- 문서 사이트(MkDocs): 빠른 시작, 가이드, 외부 API, 운영 체크리스트, 업그레이드, 문제 해결. GitHub Pages 자동 배포
- `RESPONSE_LANGUAGE`: 답변 언어 설정 (`auto` 또는 언어 코드)
- `QUERY_SYNONYMS_FILE`: 쿼리 확장 동의어 사전 교체·끄기

### Changed

- 벡터 DB 접근을 `VectorDBProvider`로 통일 (워크스페이스·헬스체크 포함)
- 문장 분할기를 언어 공통으로 변경 (일반·CJK 문장부호 + 한국어 종결어미)
- 쿼리 확장 전략 `korean_synonyms`를 `synonyms`로 이름 변경 (기존 이름도 허용)

### Security

- 대화 세션을 사용자별로 분리. 다른 사용자의 대화를 목록·조회·내보내기·삭제하거나 이어갈 수 없습니다. 관리자는 `all_users=true`로 전체 조회.
- LLM 답변의 raw HTML을 정화(rehype-sanitize). 문서 내용을 통해 스크립트·이벤트 속성이 화면에 주입되던 위험 제거.
- 로그인 후 이동 경로를 사이트 내부로 제한(오픈 리다이렉트).
- 피드백 조회·통계는 관리자만.

### Performance

- 동기 작업만 하는 API 핸들러를 스레드 풀에서 실행. LLM 답변을 생성하는 동안 다른 요청과 스트림이 멈추던 문제.
- LLM 호출 HTTP 연결 재사용, 고정 문서 조회 시 컬렉션 전체 스캔 제거, 쿼리 확장 리랭크를 한 번으로.
- 임베딩 모델·리랭커가 동시 요청에 두 번 로드되지 않도록 잠금.

### Fixed

- 재시작하면 키워드(sparse) 검색 인덱스가 바뀌어 하이브리드 검색이 틀어지던 문제 (전체 재인덱싱 필요).
- 위젯 토큰이 origin의 `:` 때문에 항상 검증에 실패하던 문제.
- `@agent` 모드가 존재하지 않는 메서드를 호출해 항상 실패하던 문제.
- 대화 요약·평가·질문 분해가 RAG 프롬프트를 거쳐 "문서에서 찾을 수 없다"로 거절되던 문제.
- 고정 문서가 문서 ID 문자열 검색으로 엉뚱한 청크를 넣던 문제.
- 관리 화면에서 고친 글로벌 시스템 프롬프트가 무시되던 문제.
- 영어 등 한국어가 아닌 PDF를 깨진 텍스트로 판단해 OCR하던 문제.
- 스트리밍: 키가 없는 프로바이더가 빈 답을 성공으로 처리하던 문제, 중간 실패 시 다른 프로바이더 답이 이어 붙던 문제.
- 재시작 후 문서 재인덱싱·삭제가 404가 나던 문제, 재인덱싱 실패를 성공으로 응답하던 문제, 삭제한 문서가 재인덱싱 때 되살아나던 문제.
- 관리자가 고른 기본 청킹 프로필이 인덱싱에 적용되지 않던 문제, 커스텀 프로필이 재시작 때 사라지던 문제.
- 워크스페이스 검색 API 500, 평가 결과 내보내기 404, 열이 하나인 CSV 인덱싱 실패, 지식그래프 유형 필터 오류, 평가 MRR 계산 오류.
- 설정 JSON 파일을 원자적으로 저장해 동시 쓰기·중단 시 파일이 깨지던 문제.
- 프론트엔드: 세션 만료 시 로그인 화면으로 이동, 끊긴 스트림 오류 표시, 한글 입력 중 Enter 오전송, 세션 삭제 후 이전 대화가 남던 문제.
- SDK: 오류 이벤트를 무시해 빈 답이 표시되던 문제.
- 워크스페이스 컬렉션이 항상 비어 있던 문제. 문서를 할당하면 기본 컬렉션의 벡터를 워크스페이스 컬렉션으로 복사하고, 해제·재인덱싱·삭제 때도 맞춰 갱신합니다. 이전 버전에서 할당한 워크스페이스는 `POST /api/workspaces/{id}/sync`로 채우세요.
- 문서를 삭제해도 벡터 DB의 청크가 남아 검색되던 문제

### Removed

- 사용하지 않던 `kiwipiepy` 의존성

## [0.2.0] - 첫 공개 준비

### Security

- 백엔드 API 접근 제어 추가. 채팅은 로그인 사용자·위젯 토큰·`PUBLIC_CHAT_ENABLED`일 때 익명만 허용하고, 그 밖의 API는 로그인, 설정·문서 등의 변경은 관리자만 허용합니다.
- 업로드 파일명의 경로 성분을 제거하고 `MAX_UPLOAD_SIZE_MB`로 크기를 제한합니다.
- 에이전트 `save_file` 도구가 LLM이 지정한 임의 경로에 쓰던 문제를 고쳤습니다. 이제 `AGENT_SAVE_DIR` 안에만 저장합니다.
- `JWT_SECRET`·`ADMIN_PASSWORD` 하드코딩 기본값을 없앴습니다. 설정하지 않으면 랜덤 값을 생성합니다.
- Docker Compose에서 Qdrant와 백엔드 포트를 127.0.0.1에만 바인딩합니다.

### Added

- `ALLOW_REGISTRATION`, `PUBLIC_CHAT_ENABLED`, `MAX_UPLOAD_SIZE_MB` 설정
- `/api/agent/files/{filename}` 에이전트 내보내기 파일 다운로드
- 백엔드 slim 이미지 변형(`BACKEND_EXTRAS`), 개발용 `compose.dev.yml`
- GitHub Actions CI, GHCR 릴리스 워크플로, Dependabot, 이슈·PR 템플릿
- `LICENSE`(MIT), `SECURITY.md`, `CONTRIBUTING.md`
- 영어 README, 설치 가이드, 설정 레퍼런스(`docs/`)
- 샘플 문서와 `make demo`, `Makefile`

### Changed

- 백엔드 이미지를 다단계 빌드·비루트 실행으로 변경
- `FlagEmbedding`·`sentence-transformers`를 `local-models` extra로 분리. torch가 없으면 리랭커를 건너뜁니다.
- 런타임 데이터(`backend/data/*.json`)를 git 추적에서 제외하고, 서비스 챗봇 설정은 예시 파일에서 초기화합니다.

### Fixed

- 교차 추론: 코드 블록 없는 JSON 응답에서 하위 질문을 파싱하지 못하던 문제
- 교차 추론: 모순이 없을 때 신뢰도가 오히려 낮게 계산되던 문제
- PGVector upsert에서 `psycopg2` 미임포트로 실패하던 문제
- Chroma·PGVector 백엔드가 참조하던 설정 필드(`CHROMA_*`, `PG_DSN`)가 없어 시작하지 못하던 문제

### Removed

- 사용하지 않던 `app/agent` 패키지, `core/widget_auth.py`, `/api/agent` 라우터, 중복 에이전트 도구·SDK 사본, 일회성 패치 스크립트
