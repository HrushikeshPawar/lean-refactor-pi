#!/bin/bash
# Usage: launch-pick.sh <effort> <row lane> [<row lane> ...], e.g. launch-pick.sh medium "fund R" "fiber D". Writes pids.txt.
# Each agent runs grok-4.7 in the `leanswarm` sandbox (kit/grok-sandbox.toml) with permission rules: it may run only
# try.py, diag.py and tok.py, write only in its own row directory, and read Lean sources plus its own row, nothing else.
KIT=$(dirname "$(readlink -f "$0")")
EXP=$(readlink -f "$KIT/..")
ROWS=$EXP/rows
REPO=$(readlink -f "$EXP/../..")
EFFORT=$1; shift
export GROK_HOME=/mnt/SharedDrive/Ubuntu-SymLinks/.grok   # grok refuses to sandbox through the ~/.grok symlink

rules() {  # permission flags for one row
  local r=$1 own=$ROWS/$1 o
  printf -- '--allow\0Bash(python3 %s/try.py *)\0' "$KIT"
  printf -- '--allow\0Bash(python3 %s/diag.py *)\0' "$KIT"
  printf -- '--allow\0Bash(cd %s && uv run --no-sync python %s/tok.py *)\0' "$REPO" "$KIT"
  printf -- '--allow\0Write(%s/**)\0--allow\0Edit(%s/**)\0' "$own" "$own"
  for o in "$KIT" "$EXP/history" "$EXP/notes" "$REPO/arena" "$REPO/addons" "$REPO/agent-text" "$REPO/docs" \
           "$REPO/tests" "$REPO/scripts" "$REPO/packages" "$REPO/runs" "$REPO/handoffs"; do
    printf -- '--deny\0Read(%s/**)\0--deny\0Grep(%s/**)\0' "$o" "$o"
  done
  for o in "$ROWS"/*/; do
    o=${o%/}; [ "$o" = "$own" ] && continue
    printf -- '--deny\0Read(%s/**)\0--deny\0Grep(%s/**)\0' "$o" "$o"
  done
}

: > $KIT/pids.txt
for spec in "$@"; do
  read -r r L <<< "$spec"
  mapfile -d '' -t flags < <(rules "$r")
  ( cd $ROWS/$r && exec grok -m grok-4.7 --reasoning-effort "$EFFORT" --sandbox leanswarm "${flags[@]}" \
      --no-subagents --disable-web-search --output-format json --prompt-file $ROWS/$r/PROMPT-$L.md \
      > $ROWS/$r/result-$L.json 2> $ROWS/$r/grok-$L.err ) &
  echo "$r $L $!" | tee -a $KIT/pids.txt
done
wait
