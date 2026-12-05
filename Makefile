.PHONY: help up dev down logs demo test test-integration lint docs

help:
	@echo "make up               전체 스택 실행 (docker compose)"
	@echo "make dev              개발 모드 실행 (백엔드 자동 리로드)"
	@echo "make down             중지"
	@echo "make logs             백엔드 로그 보기"
	@echo "make demo             스택 실행 + 샘플 문서 업로드 (ADMIN_PASSWORD 필요)"
	@echo "make test             백엔드 단위 테스트"
	@echo "make test-integration Qdrant 통합 테스트 (Qdrant 실행 필요)"
	@echo "make lint             백엔드·프론트엔드 린트"
	@echo "make docs             문서 사이트 미리보기 (http://127.0.0.1:8000)"

up:
	mkdir -p data/uploads backend/data docker_volume/models
	docker compose up -d --build

dev:
	mkdir -p data/uploads backend/data docker_volume/models
	docker compose -f docker-compose.yml -f compose.dev.yml up --build

down:
	docker compose down

logs:
	docker compose logs -f backend

demo:
	./scripts/demo.sh

test:
	cd backend && uv run pytest -q

test-integration:
	cd backend && uv run pytest -q -m integration

lint:
	cd backend && uvx ruff@0.14.0 check app tests
	cd frontend && npx eslint . && npx tsc --noEmit

docs:
	uvx --with 'mkdocs-material==9.*' mkdocs serve
