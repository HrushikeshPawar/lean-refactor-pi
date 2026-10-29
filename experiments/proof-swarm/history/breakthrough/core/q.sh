#!/bin/bash
S=$(dirname "$(readlink -f "$0")")
while [ "$(free -g | awk '/Mem/{print $7}')" -lt 6 ]; do sleep 20; done
(cat $S/head.lean; cat $1; echo; echo "end Core") > $S/_full.lean
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces/strata-v4.29.1
time timeout 600 lake env lean $S/_full.lean 2>&1 | grep -v "^warning: \|linter\|Note: " | head -${2:-60}
