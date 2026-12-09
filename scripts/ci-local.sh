#!/usr/bin/env bash
# Локальний прогін тих самих перевірок, що виконує CI (.github/workflows/ci.yml):
#   Python-сервіси: Ruff → compileall/import → pytest
#   Frontend:       ESLint → esbuild build → node:test
#   Dockerfile-и:   hadolint (якщо встановлений)
# Використання:  ./scripts/ci-local.sh
# Потрібно: Python 3.12+, Node.js 22+, npm. Кожен Python-сервіс ставиться у власний .venv.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAILED=()

step() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }

run_python_service() {
  local service="$1"
  local dir="${ROOT}/services/${service}"
  step "Python · ${service}"
  (
    cd "${dir}"
    if [ ! -d .venv ]; then python3 -m venv .venv; fi
    # shellcheck disable=SC1091
    source .venv/bin/activate
    python -m pip install -q -r requirements-dev.txt
    echo "-- Lint (Ruff)";  ruff check . && ruff format --check .
    echo "-- Build";        python -m compileall -q app && python -c "import app.main"
    echo "-- Test";         python -m pytest -q
  ) || FAILED+=("python:${service}")
}

run_frontend() {
  step "Frontend"
  (
    cd "${ROOT}/services/frontend"
    npm ci --no-audit --no-fund --silent
    echo "-- Lint (ESLint)"; npx eslint .
    echo "-- Build";         npm run -s build
    echo "-- Test";          npm test --silent
  ) || FAILED+=("frontend")
}

run_hadolint() {
  step "Dockerfiles (hadolint)"
  if ! command -v hadolint >/dev/null 2>&1; then
    echo "hadolint не встановлено — крок пропущено (у CI він виконується завжди)"
    return
  fi
  for service in inventory-service analytics-service frontend; do
    hadolint --failure-threshold warning "${ROOT}/services/${service}/Dockerfile" \
      && echo "${service}: OK" || FAILED+=("hadolint:${service}")
  done
}

run_python_service inventory-service
run_python_service analytics-service
run_frontend
run_hadolint

echo
if [ "${#FAILED[@]}" -eq 0 ]; then
  printf '\033[1;32mУсі перевірки пройдено ✅\033[0m\n'
else
  printf '\033[1;31mПомилки в: %s\033[0m\n' "${FAILED[*]}"
  exit 1
fi
