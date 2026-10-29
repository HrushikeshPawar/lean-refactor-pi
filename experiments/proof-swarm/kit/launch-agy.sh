#!/bin/bash
# Starts 8 agy agents (4 rows x lanes D,R) in parallel; writes pids.txt (row lane pid). Stop with ./stop.sh
KIT=$(dirname "$(readlink -f "$0")")
ROWS=$KIT/../rows
: > $KIT/pids.txt
for r in fiber fund fsub inter; do
  for L in D R; do
    ( cd $ROWS/$r && exec agy --model gemini-3.8-flash-medium --sandbox --dangerously-skip-permissions --output-format json --print-timeout 60m -p "$(cat $ROWS/$r/PROMPT-$L.md)" > $ROWS/$r/result-$L.json 2> $ROWS/$r/agy-$L.err ) &
    echo "$r $L $!" | tee -a $KIT/pids.txt
  done
done
wait
