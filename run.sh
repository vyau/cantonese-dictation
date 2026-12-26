#!/usr/bin/env bash
set -euo pipefail
# Launch the Cantonese dictation daemon (foreground). Ctrl+C to quit.
cd "$(dirname "$0")"

# Activate virtual environment if it exists
if [ -f .venv/bin/activate ]; then
    source .venv/bin/activate
fi

export PYTHONPATH="$(pwd)${PYTHONPATH:+:$PYTHONPATH}"
export DISPLAY="${DISPLAY:-:0}"
exec python3 dictate.py "$@"