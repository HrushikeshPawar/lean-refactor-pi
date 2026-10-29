#!/bin/bash
# Launch a from-scratch swarm: launch.sh <run> [grok-effort]. 4 agy agents (gemini flash medium) + 4 grok agents (grok-4.7).
# Writes <run>/pids.txt (cli agent pid). Stop with ../kit/stop.sh-style tree kill: fresh/stop.sh <run>.
HERE=$(dirname "$(readlink -f "$0")"); EXP=$(readlink -f "$HERE/.."); KIT=$EXP/kit; REPO=$(readlink -f "$EXP/../..")
RUN=$HERE/$1; EFFORT=${2:-medium}; export GROK_HOME=/mnt/SharedDrive/Ubuntu-SymLinks/.grok
SRC=$(python3 -c "import json;m=json.load(open('$KIT/meta.json'));print(next(v['file'] for v in m.values() if v['row']==open('$RUN/agy/a1/row.txt').read().strip()))")
rules() {  # grok permission flags for one agent dir
  local own=$1 o
  printf -- '--allow\0Bash(python3 %s/try.py *)\0--allow\0Bash(python3 %s/diag.py *)\0' "$KIT" "$KIT"
  printf -- '--allow\0Bash(cd %s && uv run --no-sync python %s/tok.py *)\0' "$REPO" "$KIT"
  printf -- '--allow\0Write(%s/**)\0--allow\0Edit(%s/**)\0' "$own" "$own"
  local base; base=$(basename "$SRC")  # the theorem's file in every workspace copy, plus scratch areas holding earlier proofs
  printf -- '--deny\0Read(%s/workspaces/**/%s)\0--deny\0Grep(%s/workspaces/**/%s)\0' "$REPO" "$base" "$REPO" "$base"
  for o in /tmp/claude-1000 /home/hrushikesh/.claude "$REPO/.git"; do
    printf -- '--deny\0Read(%s/**)\0--deny\0Grep(%s/**)\0' "$o" "$o"; done
  for o in "$KIT" "$EXP/rows" "$EXP/history" "$EXP/notes" "$REPO/arena" "$REPO/addons" "$REPO/agent-text" "$REPO/docs" \
           "$REPO/tests" "$REPO/scripts" "$REPO/packages" "$REPO/runs" "$REPO/handoffs" "$REPO/benchmark" "$REPO/vendor"; do
    printf -- '--deny\0Read(%s/**)\0--deny\0Grep(%s/**)\0' "$o" "$o"; done
  for o in "$RUN"/*/*/; do o=${o%/}; [ "$o" = "$own" ] && continue
    printf -- '--deny\0Read(%s/**)\0--deny\0Grep(%s/**)\0' "$o" "$o"; done
}
: > $RUN/pids.txt
for a in a1 a2 a3 a4; do
  d=$RUN/agy/$a
  ( cd $d && exec agy --model gemini-3.8-flash-medium --sandbox --dangerously-skip-permissions --output-format json --print-timeout 60m \
      -p "$(cat $d/PROMPT.md)" > $d/result.json 2> $d/agent.err ) &
  echo "agy $a $!" | tee -a $RUN/pids.txt
  d=$RUN/grok/$a; mkdir -p $d/.grok; cp $EXP/rows/fund/.grok/config.toml $d/.grok/
  mapfile -d '' -t flags < <(rules "$d")
  ( cd $d && exec grok -m grok-4.7 --reasoning-effort "$EFFORT" --sandbox leanswarm "${flags[@]}" --no-subagents --disable-web-search \
      --output-format json --prompt-file $d/PROMPT.md > $d/result.json 2> $d/agent.err ) &
  echo "grok $a $!" | tee -a $RUN/pids.txt
done
