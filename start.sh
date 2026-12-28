#!/usr/bin/env bash
# BillBharosa: one-command start on Linux and macOS.
# First run: makes a Python environment, installs the packages and creates .env (a few minutes).
# Every run: starts the app and opens http://127.0.0.1:8080 in your browser.
set -e
cd "$(dirname "$0")"

PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ]; then
  echo "Python 3.11 or newer is needed. Install it from https://www.python.org/downloads/ and run ./start.sh again."
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "Making the Python environment in .venv ..."
  "$PY" -m venv .venv
fi
if [ ! -f .venv/installed.txt ]; then
  echo "Installing the packages. This happens only once ..."
  .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.lock
  echo done > .venv/installed.txt
fi
[ -f .env ] || cp .env.example .env

echo
echo "BillBharosa is starting. Your browser opens by itself."
echo "Click \"Try BillBharosa\" to load the five sample bills. Press Ctrl+C to stop."
echo
exec .venv/bin/python run.py --open
