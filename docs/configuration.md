# 설정 레퍼런스

mAI-Brain 백엔드는 환경변수로 설정합니다. 로컬 개발에서는 `backend/.env`, Docker Compose에서는 루트 `.env`를 사용합니다(`docker-compose.yml`의 `environment`로 컨테이너에 전달됩니다).

LLM·임베딩 프로바이더는 관리자 화면(설정 → 프로바이더)에서 바꿀 수 있습니다. 화면에서 저장한 값은 `backend/data/provider_settings.json`에 저장되고, 아래 `LLM_PROVIDER`·`EMBEDDING_PROVIDER` 환경변수보다 우선합니다.

## 보안·접근 제어

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `JWT_SECRET` | (자동 생성) | 로그인 토큰 서명 키. 비우면 `backend/data/.jwt_secret`에 랜덤 값을 만들어 씁니다. 여러 인스턴스를 띄우면 직접 지정하세요. |
| `ADMIN_USERNAME` | `admin` | 관리자 계정이 하나도 없을 때 만드는 초기 관리자 이름 |
| `ADMIN_PASSWORD` | (자동 생성) | 초기 관리자 비밀번호. 비우면 랜덤 값을 만들어 백엔드 로그에 한 번 출력합니다. |
| `ALLOW_REGISTRATION` | `true` | `false`면 회원가입 API를 막습니다. 계정은 관리자가 만듭니다. |
| `PUBLIC_CHAT_ENABLED` | `true` | `true`면 로그인 없이 `/api/chat`, `/api/chat/stream`을 호출할 수 있습니다(서비스 챗봇 SDK용). |
| `MAX_UPLOAD_SIZE_MB` | `100` | 문서 업로드 최대 크기 |
| `CORS_ORIGINS` | `["http://localhost:3000","http://localhost:3001"]` | 백엔드를 직접 호출할 수 있는 origin (JSON 배열). nginx 프록시를 쓰면 같은 origin이므로 영향이 없습니다. |
| `WIDGET_TOKEN_SECRET` | (자동 생성) | 위젯 익명 토큰 서명 키. 비우면 `backend/data/.widget_secret`에 생성합니다. |
| `WIDGET_BASE_URL` | `http://localhost:3000` | 위젯 삽입 스니펫에 들어가는 프론트엔드 주소 |

## LLM

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama-cloud` | `ollama-cloud` 또는 `deepseek`. 다른 OpenAI 호환 프로바이더는 관리자 화면에서 추가합니다. |
| `DEEPSEEK_API_KEY` | | DeepSeek API 키 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com/v1` | |
| `DEEPSEEK_MODEL` | `deepseek-chat` | |
| `OLLAMA_API_KEY` | | Ollama Cloud API 키 |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama 주소. Docker Compose 기본값은 `https://ollama.com/api/chat` |
| `OLLAMA_MODEL` | `glm-5.1` | Ollama 모델 이름 |

## 임베딩

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `EMBEDDING_PROVIDER` | `local` | `local`(bge-m3, `local-models` extra 필요), `api`, `ollama`. Docker Compose 기본값은 `api` |
| `OPENAI_API_KEY` | | `api` 임베딩에서 OpenAI를 쓸 때 |
| `EMBEDDING_API_PROVIDER` | `openai` | `openai`, `jina`, `cohere` 등 |
| `EMBEDDING_API_MODEL` | | 비우면 프로바이더 기본 모델 |
| `EMBEDDING_API_BASE_URL` | | OpenAI 호환 엔드포인트를 직접 지정할 때 |
| `EMBEDDING_API_KEY` | | 임베딩 전용 API 키 |
| `COHERE_API_KEY` | | Cohere 임베딩 |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | `ollama` 임베딩 모델 |
| `OLLAMA_EMBEDDING_DIM` | `768` | 위 모델의 차원 |
| `HF_TOKEN` | | HuggingFace 모델 다운로드 토큰 (로컬 모델) |

임베딩 프로바이더를 바꾸면 벡터 차원이 달라지므로 문서를 다시 인덱싱해야 합니다(관리자 화면 또는 `POST /api/documents/reindex-all`).

## 벡터 DB

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `VECTOR_DB` | `qdrant` | `qdrant`, `chroma`, `pgvector` |
| `QDRANT_URL` | `http://localhost:6333` | Docker Compose에서는 `http://qdrant:6333` |
| `QDRANT_COLLECTION_NAME` | `mai_brain_documents` | 기본 컬렉션 이름 (Chroma·PGVector도 같은 이름 사용) |
| `CHROMA_PERSIST_DIR` | `data/chroma` | Chroma 로컬 저장 위치 |
| `CHROMA_HOST` / `CHROMA_PORT` | `` / `8000` | 원격 Chroma 서버를 쓸 때 |
| `PG_DSN` | | 예: `postgresql://user:password@localhost:5432/mai_brain` |

> 지식그래프 기능은 현재 Qdrant에서만 동작합니다. 다른 벡터 DB에서는 `/api/kg/*`가 501을 돌려줍니다.

## 검색·청킹·리랭커

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `700` / `150` | 기본 청킹 크기(문자). 관리자 화면의 청킹 프로필이 우선합니다. |
| `TOP_K_FACT` / `TOP_K_SUMMARY` / `TOP_K_COLUMN` / `TOP_K_REASONING` | `5` / `8` / `18` / `15` | 모드별 검색 결과 수 (리랭커를 끈 경우) |
| `RERANKER_ENABLED` | `true` | torch가 설치되지 않은 slim 이미지에서는 자동으로 건너뜁니다. |
| `RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | |
| `RERANKER_MIN_SCORE` | `0.0` | 이 점수 미만 결과 제외 |
| `QUERY_SYNONYMS_FILE` | | 쿼리 확장(`synonyms` 전략) 동의어 사전. 비우면 내장 한국어 법률/비즈니스 사전, `none`이면 끄고, 경로를 주면 `{"용어": ["동의어", ...]}` 형식 JSON을 씁니다. 예시: `examples/synonyms/en-business.json` |

## OCR

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `OCR_PROVIDER` | `surya` | `surya`(`ocr` extra 필요), `tesseract`, `none` |
| `OCR_LANGUAGES` | `["ko","en"]` | |
| `OCR_DPI` | `200` | |
| `OCR_MAX_PAGES` | `500` | |
| `OCR_ENABLE_TABLE` | `true` | 표 추출 |

## 음성 (선택)

| 변수 | 설명 |
| --- | --- |
| `VOICE_WHISPER_API_KEY` | 음성 인식(STT) |
| `VOICE_ELEVENLABS_API_KEY`, `VOICE_ELEVENLABS_VOICE_ID` | 음성 합성(TTS) |

## 경로

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `UPLOAD_DIR` | `data/uploads` (Docker: `/data/uploads`) | 업로드 원본 저장 위치 |
| `AGENT_SAVE_DIR` | `backend/data/agent_exports` | 에이전트가 저장한 파일 위치 |
| `USERS_DB_PATH` | `backend/data/users.db` | 사용자 DB |
| `SESSIONS_DB_PATH` | `backend/data/sessions.db` | 대화 세션 DB |
| `WIDGET_SETTINGS_PATH` | `backend/data/widget_settings.json` | 위젯 설정 |

## 앱·서비스 챗봇

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `APP_NAME` | `mAI-Brain` | UI와 API 문서에 표시되는 이름 |
| `RESPONSE_LANGUAGE` | `ko` | 답변 언어. `auto`(질문과 같은 언어), 언어 코드(`ko`, `en`, `ja`, `zh`, `es`, `fr`, `de`, `vi`) 또는 언어 이름 |
| `SERVICE_CHAT_SHOW_SOURCES` | `false` | 서비스 챗봇 답변에 출처 표시 |
| `DEBUG` | `false` | |

`RESPONSE_LANGUAGE`는 모든 답변(일반 채팅, 서비스 챗봇, 교차 추론, 에이전트)에 적용됩니다. 0.2.0 이전 버전에서 업그레이드했다면 `backend/data/prompts/system_prompts.json`이나 관리자 화면의 시스템 프롬프트에 "항상 한국어로 답변하라" 같은 문장이 남아 있을 수 있으니, 다른 언어로 바꿀 때는 함께 지워 주세요.

서비스 챗봇의 문구, FAQ, 빠른 답변 버튼은 `backend/data/service_chat_config.json`에서 바꿉니다. 이 파일이 없으면 첫 실행 때 `service_chat_config.example.json`을 복사해 만듭니다.

## 프론트엔드 (빌드 시점)

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `` | 비우면 같은 origin의 `/api`를 호출합니다(nginx 프록시). 개발 서버에서는 `http://localhost:8000` |
| `NEXT_PUBLIC_APP_NAME` | `mAI-Brain` | |
| `FRONTEND_PORT` | `3000` | Docker Compose에서 프론트엔드를 여는 포트 |
