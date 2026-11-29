#!/usr/bin/env bash
# Start SnitchZero. Extra arguments are passed through (e.g. --demo, --hunt-mode hotcold).
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$APP_DIR/.venv/bin/python"
[[ -x "$PY" ]] || PY=python3
cd "$APP_DIR"
exec "$PY" -m snitchzero "$@"
