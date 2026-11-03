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

if [ "$SKIP_INDEXES" = 0 ]; then
  # Packet caches (context, profile, heartbeat floor) a fresh run reads at start. Same rules as the indexes:
  # list in packet-cache.txt, download to staging, never replace a file already in runs/cache.
  PC=runs/cache
  DLP=runs/cache/packet-download
  mkdir -p "$DLP"
  while read -r f; do
    [ -n "$f" ] || continue
    [ -f "$PC/$f" ] && continue
    mkdir -p "$DLP/$(dirname "$f")" "$PC/$(dirname "$f")"
    curl -fsSL --retry 3 -o "$DLP/$f" "https://huggingface.co/datasets/$HF_DATASET/resolve/main/packet-cache/$f" \
      && mv "$DLP/$f" "$PC/$f" \
      || { echo "setup: could not download packet-cache/$f; the run builds it." >&2; rm -f "$DLP/$f"; }
  done < benchmark/derived/packet-cache.txt
  rm -rf "$DLP"
fi

status=0
# Find what already exists (elan toolchains; Lean projects under workspaces/ or $ARENA_WORKSPACES_DIR) and
# build only what is missing. Provision itself links found copies and skips their builds.
if uv run arena provision --check; then
  echo "setup: every toolchain and workspace was found; no builds needed (provision only links them and checks indexes)."
else
  echo "setup: hint: set ARENA_WORKSPACES_DIR=/path/to/your/lean/projects to reuse existing builds."
fi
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
