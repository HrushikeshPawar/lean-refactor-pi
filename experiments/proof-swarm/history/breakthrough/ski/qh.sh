#!/bin/bash
# usage q.sh cand.lean ; quick local compile with heartbeat count
S=$(dirname "$(readlink -f "$0")")
while [ "$(free -g | awk '/Mem/{print $7}')" -lt 6 ]; do sleep 20; done
(cat $S/head.lean; echo "set_option Elab.async false in"; echo "#count_heartbeats in"; cat $1) > $S/_full.lean
echo "end SKI
end Cslib" >> $S/_full.lean
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces/cslib-v4.33.0-rc2
time timeout 600 lake env lean $S/_full.lean 2>&1 | grep -E "error|Used|heartbeats|^real" | head -${2:-40}
