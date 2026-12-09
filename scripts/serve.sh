#!/usr/bin/env bash
# 启动「证阶」后端（默认 127.0.0.1:13010）。
# 依赖见 backend/requirements.txt；可用 PYTHON=/path/to/python 指定解释器，
# 或先 python3 -m venv /tmp/ls-venv && /tmp/ls-venv/bin/pip install -r backend/requirements.txt。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/backend"
PY="${PYTHON:-python3}"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-13010}"
exec "$PY" -m uvicorn app.main:app --host "$HOST" --port "$PORT"
