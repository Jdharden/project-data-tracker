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

# 1. Make sure the runtime deps are installed.
echo "==> Installing runtime requirements"
"$PYTHON" -m pip install --quiet -r requirements.txt

# 2. Make sure PyInstaller is installed.
if ! "$PYTHON" -c "import PyInstaller" 2>/dev/null; then
    echo "==> Installing PyInstaller"
    "$PYTHON" -m pip install --quiet pyinstaller
fi

# 3. Wipe previous builds so we start clean.
echo "==> Cleaning previous build/ and dist/"
rm -rf build dist

# 4. Build.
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
