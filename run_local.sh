#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then PYTHON=python; fi
"$PYTHON" - <<'PY'
import sys
if not ((3, 11) <= sys.version_info[:2] < (3, 15)):
    raise SystemExit("Cyber Sentinel Enterprise v2.0 requires Python 3.11, 3.12, 3.13 or 3.14.")
PY
if [ -x .venv/bin/python ]; then
  if ! .venv/bin/python -c 'import sys; assert (3, 11) <= sys.version_info[:2] < (3, 15)' >/dev/null 2>&1; then
    echo "Existing virtual environment uses an unsupported Python version; recreating it."
    rm -rf .venv
  fi
fi
if [ ! -x .venv/bin/python ]; then "$PYTHON" -m venv .venv; fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev]'
exec .venv/bin/python -m app.cli serve
