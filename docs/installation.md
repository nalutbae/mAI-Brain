# 설치 가이드

mAI-Brain을 실행하는 방법은 세 가지입니다. 처음이라면 Docker Compose를 권합니다.

| 방법 | 필요한 것 | 용도 |
| --- | --- | --- |
| Docker Compose | Docker | 빠르게 써 보기, 단일 서버 운영 |
| 개발 모드 (Compose + 소스 마운트) | Docker | 백엔드 코드를 고치며 실행 |
| 로컬 개발 환경 | Python 3.11+, uv, Node.js 20+ | 백엔드·프론트엔드 개발 |

## 1. Docker Compose

```bash
git clone https://github.com/nalutbae/mAI-Brain.git mai-brain && cd mai-brain
cp .env.example .env
```

`.env`에서 최소한 다음을 채웁니다.

- LLM: `LLM_PROVIDER`와 해당 API 키 (`DEEPSEEK_API_KEY` 또는 `OLLAMA_API_KEY`)
- 임베딩: `EMBEDDING_PROVIDER=api`이면 `OPENAI_API_KEY`
- 관리자: `ADMIN_PASSWORD` (비우면 랜덤 생성 후 로그에 출력)

```bash
make up          # 또는: docker compose up -d --build
```

브라우저에서 `http://localhost:3000`에 접속해 관리자 계정으로 로그인합니다. 비밀번호를 비워 두었다면 다음 명령으로 확인합니다.

```bash
docker compose logs backend | grep "초기 관리자"
```

샘플 문서까지 한 번에 올려 보려면:

```bash
ADMIN_PASSWORD=원하는비밀번호 make demo
```

### 이미지 변형

| 변형 | 빌드 방법 | 특징 |
| --- | --- | --- |
| full (기본) | `docker compose up -d --build` | 로컬 임베딩(bge-m3)·리랭커 포함. torch 때문에 이미지가 수 GB |
| slim | `BACKEND_EXTRAS="--extra doc-parsers" docker compose up -d --build` | API 임베딩 전용, 리랭커 비활성. `EMBEDDING_PROVIDER=api` 필요 |

### 데이터 위치

| 경로 | 내용 |
| --- | --- |
| `data/uploads/` | 업로드한 원본 문서 |
| `data/qdrant_storage/` | Qdrant 벡터 데이터 |
| `backend/data/` | 사용자 DB, 세션, 설정, 시크릿(`.jwt_secret`, `.widget_secret`) |
| `docker_volume/models/` | HuggingFace 모델 캐시 |

백업할 때는 이 네 디렉토리를 함께 보관하세요.

### Linux에서 권한 오류가 날 때

백엔드 컨테이너는 uid 1000 사용자로 실행됩니다. 위 디렉토리가 root 소유로 만들어졌다면 쓰기에 실패합니다.

```bash
mkdir -p data/uploads backend/data docker_volume/models
sudo chown -R 1000:1000 data/uploads backend/data docker_volume/models
```

## 2. 개발 모드

백엔드 소스를 컨테이너에 마운트하고 변경 시 자동으로 다시 시작합니다.

```bash
make dev   # docker compose -f docker-compose.yml -f compose.dev.yml up --build
```

## 3. 로컬 개발 환경

```bash
# Qdrant만 Docker로
docker compose up -d qdrant

# 백엔드
cd backend
cp ../.env.example .env            # 필요한 값 수정
uv sync --extra dev --extra doc-parsers          # 로컬 모델까지: --extra local-models
uv run uvicorn app.main:app --reload --port 8000

# 프론트엔드 (다른 터미널)
cd frontend
npm ci
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

### 선택 의존성 (extras)

| extra | 내용 |
| --- | --- |
| `local-models` | bge-m3 로컬 임베딩, bge 리랭커 (torch) |
| `doc-parsers` | DOCX, DOC, HWP, XLSX, XLS, HTML/URL 파서 |
| `ocr` | surya OCR, 표 추출 |
| `api-embedding` | Cohere 임베딩 |
| `dev` | pytest 등 개발 도구 |

## 다음 단계

- 모든 설정 항목: [configuration.md](configuration.md)
- 운영 배포 체크리스트: [operations/deployment.md](operations/deployment.md)
- 웹사이트에 챗봇 붙이기: [guides/service-chatbot.md](guides/service-chatbot.md)
