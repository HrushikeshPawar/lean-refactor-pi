#!/bin/bash
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi
f=$(dirname "$(readlink -f "$0")")/$1
uv run arena-check eval --json "$(cat $f.name)" $f.lean > $f.json 2>$f.err
