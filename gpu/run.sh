#!/usr/bin/env bash
set -euo pipefail
# Navigate to the repo root so that "import dictate" resolves.
cd "$(dirname "$0")/.."

# Activate virtual environment if it exists
if [ -f .venv/bin/activate ]; then
    source .venv/bin/activate
fi

export PYTHONPATH="$(pwd)${PYTHONPATH:+:$PYTHONPATH}"
export DISPLAY="${DISPLAY:-:0}"
exec python3 gpu/dictate.py "$@"
