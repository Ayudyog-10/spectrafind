#!/usr/bin/env bash
# macOS launcher for running SpectraFind from the source code (double-click in Finder).
# First run creates a private Python environment in .venv and installs the requirements (several minutes).
cd "$(dirname "$0")/.."
PY=$(command -v python3.12 || command -v python3)
if [[ -z "$PY" ]]; then osascript -e 'display alert "SpectraFind" message "Python 3.12 is required: https://www.python.org/downloads/"'; exit 1; fi
if [[ ! -x .venv/bin/python ]]; then
  "$PY" -m venv .venv && .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirement.txt || exit 1
fi
exec .venv/bin/python main.py
