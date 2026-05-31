#!/usr/bin/env bash
# Требуется Python 3.10+ (рекомендуется 3.12) для MarkItDown
set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON=""
for candidate in python3.12 python3.11 python3.10 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    version=$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
    major=${version%%.*}
    minor=${version#*.}
    if [ "$major" -ge 3 ] && [ "$minor" -ge 10 ]; then
      PYTHON=$candidate
      break
    fi
  fi
done

if [ -z "$PYTHON" ]; then
  echo "Ошибка: нужен Python 3.10 или новее (MarkItDown)."
  echo "Установите: brew install python@3.12"
  exit 1
fi

echo "Используем: $PYTHON ($($PYTHON --version))"

rm -rf .venv
"$PYTHON" -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt ruff

echo "Готово. Запуск: .venv/bin/uvicorn app.main:app --reload"
