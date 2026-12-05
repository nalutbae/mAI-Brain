# Changelog

이 프로젝트의 주요 변경 사항을 기록합니다.
형식은 [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/)를, 버전은 [Semantic Versioning](https://semver.org/lang/ko/)을 따릅니다.

## [Unreleased]

### Added

- `RESPONSE_LANGUAGE`: 답변 언어 설정 (`auto` 또는 언어 코드)
- `QUERY_SYNONYMS_FILE`: 쿼리 확장 동의어 사전 교체·끄기

### Changed

- 벡터 DB 접근을 `VectorDBProvider`로 통일 (워크스페이스·헬스체크 포함)
- 문장 분할기를 언어 공통으로 변경 (일반·CJK 문장부호 + 한국어 종결어미)
- 쿼리 확장 전략 `korean_synonyms`를 `synonyms`로 이름 변경 (기존 이름도 허용)

### Fixed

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
