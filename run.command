#!/usr/bin/env bash
#
# run.command — double-clickable launcher for Project/Data Tracker.
#
# On macOS, double-click this file in Finder. It will:
#   1. Create a local virtualenv at .venv/ if one doesn't exist yet
#   2. Install Flask, markdown, and PyYAML into that venv
#   3. Launch the desktop app (Tk control window + browser)
#
# Subsequent runs reuse the same .venv/, so steps 1 and 2 are skipped
# and the app comes up immediately.
#
# To stop the app, click the "Quit" button in the launcher window or
# close the Terminal window this script opened.

set -euo pipefail

# Move to the directory this script lives in, so relative paths work
# regardless of where it was invoked from.
cd "$(dirname "${BASH_SOURCE[0]}")"

PYTHON="${PYTHON:-python3}"
VENV_DIR=".venv"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "Error: $PYTHON not found on PATH."
    echo "Install Python 3 from https://www.python.org/downloads/ and try again."
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi

# 1. Create the venv on first run.
if [ ! -d "$VENV_DIR" ]; then
    echo "==> First run: creating virtualenv at $VENV_DIR/"
    "$PYTHON" -m venv "$VENV_DIR"
    echo "==> Installing dependencies (Flask, markdown, PyYAML)"
    "$VENV_DIR/bin/pip" install --quiet --upgrade pip
    "$VENV_DIR/bin/pip" install --quiet -r requirements.txt
    echo "==> Setup complete."
    echo
fi

# 2. Sanity check — if Flask vanished somehow, reinstall.
if ! "$VENV_DIR/bin/python" -c "import flask" 2>/dev/null; then
    echo "==> Flask not found in venv, reinstalling dependencies"
    "$VENV_DIR/bin/pip" install --quiet -r requirements.txt
fi

# 3. Launch the desktop UI.
echo "==> Launching Project/Data Tracker..."
exec "$VENV_DIR/bin/python" launcher.py
