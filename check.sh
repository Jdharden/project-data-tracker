#!/usr/bin/env bash
#
# check.sh — preflight diagnostic for Project/Data Tracker.
#
# Run this on any Mac to find out whether the app will run there,
# what setup it might still need, and which "run mode" you should use.
#
# Three run modes:
#   - Pre-built .app   : double-click. Needs nothing on the target Mac
#                        except a compatible CPU + macOS version.
#   - run.command      : double-click. Needs Python 3 + tkinter.
#   - python3 app.py   : terminal mode. Needs Python 3 (no tkinter needed).
#
# Usage:
#     ./check.sh

set -u

PASS="\033[32m✓\033[0m"
FAIL="\033[31m✗\033[0m"
WARN="\033[33m!\033[0m"
INFO="\033[36mi\033[0m"

ok=true
needs_python_tk=false
needs_python=false

echo
echo "=== Project/Data Tracker — compatibility check ==="
echo

# ---------------------------------------------------------------------------
# macOS version + architecture
# ---------------------------------------------------------------------------
if [[ "$(uname -s)" == "Darwin" ]]; then
    macos="$(sw_vers -productVersion 2>/dev/null || echo unknown)"
    arch="$(uname -m)"
    echo -e "$INFO macOS:        $macos"
    echo -e "$INFO Architecture: $arch  ($([ "$arch" = "arm64" ] && echo "Apple Silicon" || echo "Intel"))"
else
    echo -e "$INFO OS:           $(uname -s) — not macOS, but the source-code mode (python3 app.py) should still work."
    arch="$(uname -m)"
fi
echo

# ---------------------------------------------------------------------------
# Python 3
# ---------------------------------------------------------------------------
if command -v python3 >/dev/null 2>&1; then
    pyver="$(python3 --version 2>&1 | sed 's/^Python //')"
    pyloc="$(command -v python3)"
    pymajor="${pyver%%.*}"
    pyminor="$(echo "$pyver" | cut -d. -f2)"
    if [[ "$pymajor" -ge 3 && "$pyminor" -ge 9 ]]; then
        echo -e "$PASS Python 3:     $pyver   ($pyloc)"
    else
        echo -e "$WARN Python 3:     $pyver — version 3.9+ recommended"
        echo "      Update via: brew upgrade python  (or python.org installer)"
    fi
else
    echo -e "$FAIL Python 3:     NOT FOUND"
    echo "      Install from https://www.python.org/downloads/"
    echo "      Or via Homebrew: brew install python3"
    ok=false
    needs_python=true
fi
echo

# ---------------------------------------------------------------------------
# Tkinter
# ---------------------------------------------------------------------------
if $needs_python; then
    echo -e "$WARN Tkinter:      can't check — install Python first"
else
    if python3 -c "import tkinter" 2>/dev/null; then
        echo -e "$PASS Tkinter:      importable"
    else
        echo -e "$FAIL Tkinter:      MISSING"
        if [[ "$pyloc" == /opt/homebrew/* || "$pyloc" == /usr/local/* ]]; then
            echo "      Homebrew Python ships tkinter separately. Install with:"
            echo "          brew install python-tk"
        else
            echo "      Reinstall Python from python.org (which includes tkinter),"
            echo "      or install Homebrew's: brew install python python-tk"
        fi
        needs_python_tk=true
    fi
fi
echo

# ---------------------------------------------------------------------------
# Port 5050
# ---------------------------------------------------------------------------
busy_5050="$(lsof -nP -iTCP:5050 -sTCP:LISTEN 2>/dev/null | tail -n +2)"
if [[ -z "$busy_5050" ]]; then
    echo -e "$PASS Port 5050:    free"
else
    echo -e "$WARN Port 5050:    in use — the launcher will fall back to a random port."
    echo "$busy_5050" | head -3 | sed 's/^/      /'
fi
echo

# ---------------------------------------------------------------------------
# Port 5000 (sanity check for AirPlay collision)
# ---------------------------------------------------------------------------
busy_5000="$(lsof -nP -iTCP:5000 -sTCP:LISTEN 2>/dev/null | tail -n +2)"
if [[ -n "$busy_5000" ]]; then
    echo -e "$INFO Port 5000:    held by another service (likely AirPlay Receiver — expected on macOS Monterey+)."
    echo "      That's why we default to 5050. No action needed."
else
    echo -e "$INFO Port 5000:    free (no AirPlay Receiver collision on this Mac)."
fi
echo

# ---------------------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------------------
echo "=== Verdict ==="
echo

if ! $ok; then
    echo -e "$FAIL Install Python 3 first, then re-run this script."
    echo
    exit 1
fi

if $needs_python_tk; then
    echo -e "$WARN python3 app.py        — will work (no tkinter needed)"
    echo -e "$FAIL ./run.command         — will crash (needs tkinter)"
    echo -e "$FAIL ./build_app.sh        — will build a broken .app (no tkinter to bundle)"
    echo
    echo "      Fix:  brew install python-tk"
    echo "      Then re-run this script."
else
    echo -e "$PASS python3 app.py        — will work"
    echo -e "$PASS ./run.command         — will work"
    echo -e "$PASS ./build_app.sh        — will produce a working .app"
fi
echo
echo -e "$INFO For a pre-built .app from another Mac, also check that the"
echo "  architecture above ($arch) matches the Mac that built it,"
echo "  or that the build used target_arch='universal2'."
echo
