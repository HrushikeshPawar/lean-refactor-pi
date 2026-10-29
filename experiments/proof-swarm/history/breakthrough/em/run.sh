#!/bin/bash
# usage: run.sh file.lean
D=/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/runs/pi-budget/v9-sol-wick-03/scratch/project
A=$(free -g | awk '/Mem/{print $7}'); [ "$A" -lt 6 ] && { echo LOWMEM $A; exit 1; }
cd $D && time lake env lean $1 2>&1 | grep -v "deprecated\|^$\|^Note\|warning: " | head -${2:-30}
