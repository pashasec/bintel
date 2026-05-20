#!/usr/bin/env bash
# Bootstrap script for bintel on Linux/macOS.
# First run: creates a virtualenv, installs deps, runs the tool.
# Subsequent runs: just runs the tool. Idempotent.
#
# Usage:   ./run.sh wmic.exe
#          ./run.sh search xsl
#          ./run.sh list --platform linux
#          ./run.sh update

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

VENV="$HERE/.venv"
SENTINEL="$VENV/.bintel_installed"

if ! command -v python3 >/dev/null 2>&1; then
    echo "error: python3 is required but not installed." >&2
    echo "  Debian/Ubuntu:  sudo apt install -y python3 python3-venv" >&2
    echo "  macOS:          brew install python" >&2
    exit 1
fi

if [ ! -d "$VENV" ]; then
    echo "[run.sh] creating virtualenv at .venv/ ..."
    if ! python3 -m venv "$VENV" 2>/dev/null; then
        echo "error: 'python3 -m venv' failed. On Debian/Ubuntu run:" >&2
        echo "  sudo apt install -y python3-venv" >&2
        exit 1
    fi
fi

# shellcheck source=/dev/null
source "$VENV/bin/activate"

if [ ! -f "$SENTINEL" ]; then
    echo "[run.sh] installing bintel and dependencies (one-time) ..."
    pip install --quiet --upgrade pip
    pip install --quiet -e .
    touch "$SENTINEL"
fi

# If first arg looks like a binary name (no leading dash, not a known subcommand),
# treat it as `bintel show <name>` so `./run.sh wmic.exe` just works.
SUBCOMMANDS="show search list update info --help --version"
if [ "$#" -gt 0 ] && [[ "$1" != -* ]]; then
    is_subcommand=0
    for sub in $SUBCOMMANDS; do
        if [ "$1" = "$sub" ]; then
            is_subcommand=1
            break
        fi
    done
    if [ "$is_subcommand" -eq 0 ]; then
        exec python -m bintel show "$@"
    fi
fi

exec python -m bintel "$@"
