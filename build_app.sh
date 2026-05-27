#!/usr/bin/env bash
#
# build_app.sh — bundle Project/Data Tracker into a double-clickable app.
#
# On macOS this produces:  dist/Project-Data Tracker.app
#     (Finder & Dock show the display name "Project/Data Tracker"; the
#      on-disk filename uses a hyphen because '/' is a path separator.)
# On Windows / Linux:      dist/Project-Data Tracker/Project-Data Tracker(.exe)
#
# Usage:
#     ./build_app.sh
#
# Requirements:
#     - Python 3.9+
#     - The runtime dependencies from requirements.txt
#     - PyInstaller (installed automatically if missing)

set -euo pipefail

cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
APP_NAME="Project-Data Tracker"
SPEC_FILE="project_data_tracker.spec"
VENV_DIR=".build-venv"

# 1. Use a virtualenv so we don't fight PEP 668's
#    "externally-managed-environment" on modern macOS / Linux.
#    If the caller already activated a venv, just reuse it.
if [ -z "${VIRTUAL_ENV:-}" ]; then
    if [ ! -d "$VENV_DIR" ]; then
        echo "==> Creating build virtualenv at $VENV_DIR/"
        "$PYTHON" -m venv "$VENV_DIR"
    fi
    PYTHON="$PWD/$VENV_DIR/bin/python"
    echo "==> Using $PYTHON"
fi

# 2. Make sure the runtime deps are installed (in the venv).
echo "==> Installing runtime requirements"
"$PYTHON" -m pip install --quiet --upgrade pip
"$PYTHON" -m pip install --quiet -r requirements.txt

# 3. Make sure PyInstaller is installed.
if ! "$PYTHON" -c "import PyInstaller" 2>/dev/null; then
    echo "==> Installing PyInstaller"
    "$PYTHON" -m pip install --quiet pyinstaller
fi

# 4. Wipe previous builds so we start clean.
echo "==> Cleaning previous build/ and dist/"
rm -rf build dist

# 5. Build.
echo "==> Running PyInstaller"
"$PYTHON" -m PyInstaller "$SPEC_FILE" --noconfirm --clean

# 5. Report where the artifact landed.
echo
if [[ "$(uname -s)" == "Darwin" && -d "dist/${APP_NAME}.app" ]]; then
    echo "Built: $(pwd)/dist/${APP_NAME}.app"
    echo
    echo "Double-click it from Finder, drag it to /Applications,"
    echo "or run it from the command line:"
    echo "    open \"dist/${APP_NAME}.app\""
elif [[ -d "dist/${APP_NAME}" ]]; then
    echo "Built: $(pwd)/dist/${APP_NAME}/"
    echo "Launch with:"
    echo "    ./dist/'${APP_NAME}'/'${APP_NAME}'"
else
    echo "Build finished but no expected artifact was found in dist/."
    echo "Check the PyInstaller output above for warnings."
    exit 1
fi
