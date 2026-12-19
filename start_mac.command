#!/bin/bash
# Akasbi LowerThirds — macOS / Linux launcher  ·  (c) Mouhssine Akasbi · MIT
cd "$(dirname "$0")"
if lsof -iTCP:8766 -sTCP:LISTEN >/dev/null 2>&1; then echo "Akasbi LowerThirds is already running"; exit 0; fi
if [ ! -d .venv ]; then python3 -m venv .venv; fi
if ! cmp -s requirements.txt .venv/req.txt; then .venv/bin/pip install -q -r requirements.txt && cp requirements.txt .venv/req.txt; fi
echo "Akasbi LowerThirds: http://127.0.0.1:8766"
exec .venv/bin/python app.py "$@"
