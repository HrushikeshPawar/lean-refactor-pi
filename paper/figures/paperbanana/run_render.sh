#!/usr/bin/env bash
# Render a hand-written description with Gemini image models, using only GEMINI_API_KEY from the repo .env.
# Usage: run_render.sh descriptions/<name>.vN.md gemini-3-pro-image gemini-nano-banana-2.1
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
key=$(grep -E '^\s*(export\s+)?GEMINI_API_KEY=' "$HERE/../../../.env" | tail -n 1 | sed -E 's/^[^=]*=//; s/^["'\'']//; s/["'\'']\s*$//')
[ -n "$key" ] || { echo "GEMINI_API_KEY missing from .env" >&2; exit 2; }
exec env -u OPENROUTER_API_KEY GOOGLE_API_KEY="$key" "$HERE/PaperBanana/.venv/bin/python" "$HERE/render.py" "$@"
