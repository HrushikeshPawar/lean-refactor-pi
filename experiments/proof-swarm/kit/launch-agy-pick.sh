#!/bin/bash
# Starts one agy agent per "<row> <lane> [model]" argument, e.g. launch-agy-pick.sh "ski R claude-opus-4-6-thinking" "inits D".
# Default model gemini-3.8-flash-medium. Writes pids.txt (row lane pid). Stop with ./stop.sh
# agy has no read/exec rules (headless needs --dangerously-skip-permissions); the prompt states the limits.
KIT=$(dirname "$(readlink -f "$0")"); ROWS=$(readlink -f "$KIT/../rows")
: > $KIT/pids.txt
for spec in "$@"; do
  read -r r L model <<< "$spec"; model=${model:-gemini-3.8-flash-medium}
  ( cd $ROWS/$r && exec agy --model "$model" --sandbox --dangerously-skip-permissions --output-format json --print-timeout 60m \
      -p "$(cat $ROWS/$r/PROMPT-$L.md)" > $ROWS/$r/result-$L.json 2> $ROWS/$r/agy-$L.err ) &
  echo "$r $L $!" | tee -a $KIT/pids.txt
done
