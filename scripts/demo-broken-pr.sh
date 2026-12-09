#!/usr/bin/env bash
# Демонстрація заблокованого Pull Request (пункт 6 лабораторної роботи).
# Створює гілку зі свідомо зламаним кодом, пушить її та відкриває PR у main.
#
#   ./scripts/demo-broken-pr.sh tests   # ламає формулу розрахунку → падають тести inventory-service
#   ./scripts/demo-broken-pr.sh lint    # додає невикористаний імпорт → падає Ruff (lint)
#
# Після демонстрації: закрийте PR і видаліть гілку
#   gh pr close <номер> --delete-branch
# Потрібно: git, gh CLI (gh auth login), чиста робоча копія на актуальній гілці main.
set -euo pipefail

MODE="${1:-tests}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT}"

if [ -n "$(git status --porcelain)" ]; then
  echo "Робоча копія має незакомічені зміни — закомітьте або сховайте їх (git stash)." >&2
  exit 1
fi

BRANCH="demo/broken-${MODE}-$(date +%s)"
git switch main
git pull --ff-only
git switch -c "${BRANCH}"

case "${MODE}" in
  tests)
    # Помилка в бізнес-логіці: залишок рахується від повної ваги, а не від ваги порожньої пляшки
    python3 - <<'EOF'
from pathlib import Path
p = Path("services/inventory-service/app/calculations.py")
src = p.read_text(encoding="utf-8")
old = "liquid_share = (weight_g - empty_weight_g) / (full_weight_g - empty_weight_g)"
new = "liquid_share = (weight_g - full_weight_g) / (full_weight_g - empty_weight_g)"
assert old in src, "очікуваний рядок не знайдено"
p.write_text(src.replace(old, new), encoding="utf-8")
EOF
    TITLE="Demo: broken calculation (tests must fail)"
    ;;
  lint)
    # Порушення лінтера: невикористаний імпорт (Ruff F401)
    sed -i.bak '1i import os' services/analytics-service/app/analytics.py
    rm -f services/analytics-service/app/analytics.py.bak
    TITLE="Demo: lint violation (Ruff must fail)"
    ;;
  *)
    echo "Невідомий режим '${MODE}'. Використайте: tests | lint" >&2
    exit 1
    ;;
esac

git commit -am "${TITLE}"
git push -u origin "${BRANCH}"
gh pr create --base main --head "${BRANCH}" --title "${TITLE}" \
  --body "Свідомо зламана зміна для демонстрації branch protection: CI має впасти, а кнопка злиття — бути заблокованою."

echo
echo "PR створено. Відкрийте його у браузері (gh pr view --web) і дочекайтесь завершення CI."
