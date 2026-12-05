# Contributing / 기여 가이드

mAI-Brain에 관심 가져 주셔서 감사합니다. 버그 제보, 문서 개선, 기능 제안, PR 모두 환영합니다.

## 개발 환경

필요한 도구: Python 3.11+, [uv](https://docs.astral.sh/uv/), Node.js 20+, Docker

```bash
# 1. 환경변수
cp .env.example .env

# 2. Qdrant만 Docker로 실행
docker compose up -d qdrant

# 3. 백엔드
cd backend
uv sync --extra dev
QDRANT_URL=http://localhost:6333 uv run uvicorn app.main:app --reload --port 8000

# 4. 프론트엔드 (다른 터미널)
cd frontend
npm ci
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

초기 관리자 비밀번호는 `.env`의 `ADMIN_PASSWORD`로 정하거나, 비워 두고 백엔드 로그에 출력된 값을 사용하세요.

## 테스트와 검사

```bash
# 백엔드
cd backend
uv run pytest                    # 단위 테스트 (외부 서비스 불필요)
uv run pytest -m integration     # Qdrant가 필요한 통합 테스트 (docker compose up -d qdrant)
uvx ruff@0.14.0 check app tests  # 린트

# 프론트엔드
cd frontend
npx eslint .
npx tsc --noEmit
```

새 기능이나 버그 수정에는 가능한 한 테스트를 함께 추가해 주세요. 외부 API 호출은 mock 처리해 CI에서 키 없이 돌 수 있게 해 주세요.

루트에서 `make test`, `make lint`로 한 번에 실행할 수도 있습니다. 문서 사이트는 `make docs`로 미리 봅니다. CI(GitHub Actions)도 같은 검사를 실행합니다.

## 브랜치와 커밋

- `main`: 릴리스 브랜치. 직접 푸시하지 않습니다.
- `develop`: 통합 브랜치. 기능 브랜치는 여기서 분기해 PR을 보냅니다.
- 커밋 메시지는 [Conventional Commits](https://www.conventionalcommits.org/) 형식을 따릅니다.
  - `feat: 워크스페이스별 리랭커 설정 추가`
  - `fix: 업로드 파일명 경로 검증`
  - `docs: 설치 가이드 보완`

## Pull Request 절차

1. 큰 변경은 먼저 이슈로 방향을 논의해 주세요.
2. PR 설명에 무엇을, 왜 바꿨는지와 테스트 방법을 적어 주세요.
3. 테스트와 린트가 통과하는지 확인해 주세요.
4. 비밀 값(API 키, `.env`, `backend/data/` 아래 런타임 파일)을 커밋하지 마세요.

## 보안 문제

보안 취약점은 공개 이슈 대신 [SECURITY.md](SECURITY.md)의 절차로 제보해 주세요.
