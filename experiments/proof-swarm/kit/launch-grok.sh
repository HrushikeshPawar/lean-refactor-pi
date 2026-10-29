#!/bin/bash
# Starts 8 grok agents (4 rows x lanes D,R) with the same sandbox and permission rules as launch-pick.sh.
# Usage: launch-grok.sh [low|medium]   (reasoning effort, default medium). Writes pids.txt; stop with ./stop.sh
exec "$(dirname "$(readlink -f "$0")")/launch-pick.sh" "${1:-medium}" \
  "fiber D" "fiber R" "fund D" "fund R" "fsub D" "fsub R" "inter D" "inter R"
