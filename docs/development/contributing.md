# 기여하기

버그 제보, 문서 개선, 기능 제안, PR 모두 환영합니다. 자세한 절차는 저장소의 [CONTRIBUTING.md](https://github.com/nalutbae/mAI-Brain/blob/main/CONTRIBUTING.md)를 보세요.

## 개발 환경 요약

```bash
docker compose up -d qdrant

cd backend
uv sync --extra dev --extra doc-parsers
uv run uvicorn app.main:app --reload --port 8000

cd frontend
npm ci
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

## 검사

```bash
make test          # 백엔드 단위 테스트
make lint          # ruff, eslint, tsc
make test-integration   # Qdrant 필요
```

## 문서 사이트

이 문서는 [MkDocs Material](https://squidfunk.github.io/mkdocs-material/)로 만듭니다.

```bash
make docs   # http://127.0.0.1:8000 미리보기
```

`main` 브랜치에 `docs/`나 `mkdocs.yml` 변경이 들어가면 GitHub Pages로 자동 배포됩니다.

## 보안 문제

공개 이슈 대신 [SECURITY.md](https://github.com/nalutbae/mAI-Brain/blob/main/SECURITY.md)의 절차로 알려 주세요.
