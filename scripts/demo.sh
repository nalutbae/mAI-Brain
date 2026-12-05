#!/usr/bin/env bash
# mAI-Brain 데모: 스택을 띄우고 examples/sample-docs 의 문서를 업로드한다.
#
#   ADMIN_PASSWORD=원하는비밀번호 ./scripts/demo.sh
#
# 관리자 계정이 아직 없을 때 ADMIN_PASSWORD 값으로 만들어진다.
# 이미 계정이 있다면 그 비밀번호를 넣어야 한다.
set -euo pipefail

cd "$(dirname "$0")/.."

BASE_URL="${MAI_BASE_URL:-http://localhost:${FRONTEND_PORT:-3000}}"

# .env 에서 ADMIN_* 값을 읽는다 (환경변수가 우선)
env_value() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }
ADMIN_USERNAME="${ADMIN_USERNAME:-$(env_value ADMIN_USERNAME)}"
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-$(env_value ADMIN_PASSWORD)}"

if [ -z "${ADMIN_PASSWORD}" ]; then
  echo "ADMIN_PASSWORD가 필요합니다. 예: ADMIN_PASSWORD=change-me ./scripts/demo.sh" >&2
  exit 1
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo ".env.example을 .env로 복사했습니다. LLM·임베딩 API 키를 채워야 답변이 생성됩니다."
fi

mkdir -p data/uploads backend/data docker_volume/models
export ADMIN_USERNAME ADMIN_PASSWORD
docker compose up -d --build

echo "백엔드가 준비될 때까지 기다립니다..."
for _ in $(seq 1 90); do
  if curl -sf "${BASE_URL}/health" >/dev/null; then ready=1; break; fi
  sleep 2
done
if [ -z "${ready:-}" ]; then
  echo "백엔드가 응답하지 않습니다. 'docker compose logs backend'를 확인하세요." >&2
  exit 1
fi

jar="$(mktemp)"
trap 'rm -f "$jar"' EXIT

login_body=$(printf '{"username":"%s","password":"%s"}' "$ADMIN_USERNAME" "$ADMIN_PASSWORD")
if ! curl -sf -c "$jar" -H 'Content-Type: application/json' \
     -d "$login_body" "${BASE_URL}/api/auth/login" >/dev/null; then
  echo "관리자 로그인에 실패했습니다. ADMIN_USERNAME/ADMIN_PASSWORD를 확인하세요." >&2
  exit 1
fi

for f in examples/sample-docs/*; do
  echo "업로드: $f"
  curl -sf -b "$jar" -F "file=@${f}" "${BASE_URL}/api/documents/upload" >/dev/null
done

echo
echo "완료. ${BASE_URL} 에서 ${ADMIN_USERNAME} 계정으로 로그인한 뒤 질문해 보세요."
echo "예: \"달빛 커피 환불 규정 알려줘\", \"How many remote days per week are allowed?\""
