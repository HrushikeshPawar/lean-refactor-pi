#!/usr/bin/env bash
# Run pb_compare.py with only the Gemini key from the repo .env (OpenRouter key hidden: PaperBanana prefers it).
# Usage: run_pb.sh plan <name> <content.md> <caption> | run_pb.sh render <name> <image-model>...
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ENV="$HERE/../../../.env"
key=$(grep -E '^\s*(export\s+)?GEMINI_API_KEY=' "$ENV" | tail -n 1 | sed -E 's/^[^=]*=//; s/^["'\'']//; s/["'\'']\s*$//')
[ -n "$key" ] || { echo "GEMINI_API_KEY not found in $ENV" >&2; exit 2; }
exec env -u OPENROUTER_API_KEY GOOGLE_API_KEY="$key" "$HERE/PaperBanana/.venv/bin/python" "$HERE/pb_compare.py" "$@"
