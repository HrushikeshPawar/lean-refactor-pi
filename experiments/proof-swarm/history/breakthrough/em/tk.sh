#!/bin/bash
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi; uv run python $(dirname "$(readlink -f "$0")")/tok.py $1 | tail -1
