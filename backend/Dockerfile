# mAI-Brain 백엔드 Dockerfile
#
# 빌드 변형 (UV_EXTRAS):
#   full (기본): 로컬 임베딩·리랭커(torch) + DOCX/HWP/XLSX 파서
#     docker build -t mai-brain-backend .
#   slim: API 임베딩만 사용, 리랭커 비활성 (이미지가 수 GB 작음)
#     docker build --build-arg UV_EXTRAS="--extra doc-parsers" -t mai-brain-backend:slim .

ARG PYTHON_VERSION=3.11

FROM ghcr.io/astral-sh/uv:0.13.13 AS uv

# ── 빌드 스테이지: 의존성 설치 ──────────────────────────────────────────────
FROM python:${PYTHON_VERSION}-slim AS builder

COPY --from=uv /uv /usr/local/bin/uv

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

ARG UV_EXTRAS="--extra local-models --extra doc-parsers"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project ${UV_EXTRAS}

COPY app ./app
RUN uv sync --frozen --no-dev ${UV_EXTRAS}

# ── 실행 스테이지 ─────────────────────────────────────────────────────────
FROM python:${PYTHON_VERSION}-slim

# OCR 런타임 (tesseract 한국어·영어)
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-kor \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data/uploads /app/data /home/app/.cache/huggingface \
    && chown -R app:app /data /app /home/app/.cache

WORKDIR /app
COPY --from=builder --chown=app:app /app /app

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/app/.cache/huggingface \
    UPLOAD_DIR=/data/uploads

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
