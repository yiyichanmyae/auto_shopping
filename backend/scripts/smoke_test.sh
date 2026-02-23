#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
API_HOST="${API_HOST:-127.0.0.1}"
API_PORT="${API_PORT:-8000}"
API_BASE="http://${API_HOST}:${API_PORT}"
INSTALL_DEPS="${INSTALL_DEPS:-1}"
RUN_MCP_CHECK="${RUN_MCP_CHECK:-1}"

log() {
  printf "[smoke] %s\n" "$1"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

require_cmd "$PYTHON_BIN"
require_cmd curl

PY_VERSION="$($PYTHON_BIN -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
PY_OK="$($PYTHON_BIN - <<'PY'
import sys
print("1" if sys.version_info >= (3, 9) else "0")
PY
)"
if [[ "$PY_OK" != "1" ]]; then
  echo "Python >= 3.9 is required. Found ${PY_VERSION}" >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  log "Creating virtual environment"
  "$PYTHON_BIN" -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

if [[ "$INSTALL_DEPS" == "1" ]]; then
  log "Installing backend dependencies"
  pip install -r requirements.txt
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
fi

log "Seeding database"
python seed.py

SERVER_PID=""
cleanup() {
  if [[ -n "$SERVER_PID" ]] && kill -0 "$SERVER_PID" >/dev/null 2>&1; then
    kill "$SERVER_PID" >/dev/null 2>&1 || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

log "Starting API server on ${API_BASE}"
uvicorn app.main:app --host "$API_HOST" --port "$API_PORT" >/tmp/auto_shopping_smoke_uvicorn.log 2>&1 &
SERVER_PID=$!

for _ in $(seq 1 40); do
  if curl -fsS "${API_BASE}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

if ! curl -fsS "${API_BASE}/health" >/dev/null 2>&1; then
  echo "API did not start. Logs:" >&2
  tail -n 120 /tmp/auto_shopping_smoke_uvicorn.log >&2 || true
  exit 1
fi

log "Health check"
curl -fsS "${API_BASE}/health"

log "Catalog endpoints"
curl -fsS "${API_BASE}/api/categories" >/dev/null
curl -fsS "${API_BASE}/api/items?limit=3" >/dev/null

log "Posting interaction events"
for i in 1 2 3 4 5; do
  curl -fsS -X POST "${API_BASE}/api/interactions" \
    -H 'Content-Type: application/json' \
    -d "{\"user_id\":1,\"item_id\":${i},\"interaction_type\":\"click\",\"duration_seconds\":$((10+i))}" >/dev/null
done
for i in 1 3 5; do
  curl -fsS -X POST "${API_BASE}/api/interactions" \
    -H 'Content-Type: application/json' \
    -d "{\"user_id\":1,\"item_id\":${i},\"interaction_type\":\"like\",\"duration_seconds\":40}" >/dev/null
done

log "Registering a second smoke user (ignore if exists)"
curl -sS -X POST "${API_BASE}/api/auth/register" \
  -H 'Content-Type: application/json' \
  -d '{"email":"smoke2@auto.shopping","password":"smoke12345","full_name":"Smoke 2"}' >/dev/null || true

for i in 2 4 5; do
  curl -fsS -X POST "${API_BASE}/api/interactions" \
    -H 'Content-Type: application/json' \
    -d "{\"user_id\":2,\"item_id\":${i},\"interaction_type\":\"view\",\"duration_seconds\":30}" >/dev/null
done

log "Training NCF model"
TRAIN_JSON="$(curl -fsS -X POST "${API_BASE}/api/admin/ncf/train" -H 'Content-Type: application/json' -d '{"epochs":2,"batch_size":16,"negative_ratio":1}')"
printf '%s\n' "$TRAIN_JSON"

log "Checking NCF model info"
NCF_INFO="$(curl -fsS "${API_BASE}/api/admin/ncf/info")"
printf '%s\n' "$NCF_INFO"

log "Refreshing recommendations"
RECS="$(curl -fsS -X POST "${API_BASE}/api/recommendations/2/refresh")"
printf '%s\n' "$RECS"

log "Checkout flow"
ORDER_CREATE="$(curl -fsS -X POST "${API_BASE}/api/orders" -H 'Content-Type: application/json' -d '{"user_id":1,"shipping_address":"123 Sunset Blvd, LA","lines":[{"item_id":1,"quantity":1,"unit_price":89.0},{"item_id":2,"quantity":1,"unit_price":65.0}]}')"
ORDER_ID="$(printf '%s' "$ORDER_CREATE" | "$PYTHON_BIN" -c 'import json,sys; print(json.load(sys.stdin)["order_id"])')"
printf '%s\n' "$ORDER_CREATE"

curl -fsS -X POST "${API_BASE}/api/orders/${ORDER_ID}/pay" -H 'Content-Type: application/json' -d '{"payment_method":"visa"}'
curl -fsS -X PATCH "${API_BASE}/api/orders/${ORDER_ID}/status" -H 'Content-Type: application/json' -d '{"status":"shipped","note":"Carrier pickup"}'
curl -fsS "${API_BASE}/api/orders/${ORDER_ID}"

log "Flushing notifications"
curl -fsS -X POST "${API_BASE}/api/notifications/flush"

log "Scheduler status"
curl -fsS "${API_BASE}/api/admin/scheduler"

log "Manual scheduler runs"
curl -fsS -X POST "${API_BASE}/api/admin/scheduler/run" -H 'Content-Type: application/json' -d '{"job_name":"train_ncf"}'
curl -fsS -X POST "${API_BASE}/api/admin/scheduler/run" -H 'Content-Type: application/json' -d '{"job_name":"refresh_recommendations"}'
curl -fsS -X POST "${API_BASE}/api/admin/scheduler/run" -H 'Content-Type: application/json' -d '{"job_name":"flush_notifications"}'

if [[ "$RUN_MCP_CHECK" == "1" ]]; then
  MCP_OK="$($PYTHON_BIN - <<'PY'
import sys
print("1" if sys.version_info >= (3, 10) else "0")
PY
)"
  if [[ "$MCP_OK" == "1" ]]; then
    log "Python >= 3.10 detected, checking MCP SDK import"
    if [[ "$INSTALL_DEPS" == "1" ]]; then
      pip install -r requirements-mcp.txt
    fi
    "$PYTHON_BIN" -c 'from mcp.server.fastmcp import FastMCP; print("mcp import ok")'
  else
    log "Skipping MCP runtime check: Python ${PY_VERSION} < 3.10"
  fi
fi

log "Smoke test completed successfully"
