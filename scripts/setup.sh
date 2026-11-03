#!/usr/bin/env bash
# One-shot, repeatable setup for reproducing the submission. Run from anywhere.
# Usage: ./scripts/setup.sh [--skip-indexes]
set -euo pipefail
cd "$(dirname "$0")/.."

SKIP_INDEXES=0
[ "${1:-}" = "--skip-indexes" ] && SKIP_INDEXES=1
HF_DATASET=Hrushi/lean-refactor-arena-indexes
IDX=runs/cache/index

fail() { echo "setup: $*" >&2; exit 1; }

command -v git  >/dev/null || fail "git is missing: install it with your package manager."
command -v curl >/dev/null || fail "curl is missing: install it with your package manager."
command -v uv   >/dev/null || fail "uv is missing: https://docs.astral.sh/uv/getting-started/installation/"
command -v node >/dev/null || fail "Node.js 22.19+ is missing: https://nodejs.org/"
command -v elan >/dev/null || fail "elan is missing: https://github.com/leanprover/elan#installation (then open a new shell)."
command -v pi   >/dev/null || fail "pi is missing: npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.4.0"
PI_V=$(pi --version 2>&1 | tail -n1)
[ "$PI_V" = "1.4.0" ] || fail "pi --version is '$PI_V', need 1.4.0: npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.4.0"

uv sync
uv run arena fetch-official

if [ "$SKIP_INDEXES" = 0 ]; then
  # Download into a staging folder; only a file that passes its checksum enters the cache, and an index
  # already in the cache (downloaded before, or built by provision) is never replaced or deleted.
  DL=runs/cache/index-download
  mkdir -p "$IDX" "$DL"
  while read -r sum f; do
    [ -f "$IDX/$f" ] && continue
    [ -s "$DL/$f" ] || curl -fsSL --retry 3 -o "$DL/$f" "https://huggingface.co/datasets/$HF_DATASET/resolve/main/$f" \
      || { echo "setup: could not download $f; provision will build it." >&2; rm -f "$DL/$f"; continue; }
    if echo "$sum  $DL/$f" | sha256sum -c --quiet - 2>/dev/null; then
      mv "$DL/$f" "$IDX/$f"
    else
      echo "setup: checksum mismatch for $f; provision will build it." >&2
      rm -f "$DL/$f"
    fi
  done < benchmark/derived/index-sha256.txt
fi

status=0
uv run arena provision --primary || status=1
uv run arena provision --rest || status=1
[ "$status" = 0 ] || echo "setup: provisioning reported a failure (a FAILED or 'index FAILED' line above); rerun ./scripts/setup.sh until none does." >&2

uv run arena bench check

mkdir -p .pi-agent
if [ ! -f .env ]; then
  cp .env.example .env
  echo "setup: created .env. Set OPENROUTER_API_KEY in it before running the campaign."
fi
[ "$status" = 0 ] && echo "setup: done." || exit 1
