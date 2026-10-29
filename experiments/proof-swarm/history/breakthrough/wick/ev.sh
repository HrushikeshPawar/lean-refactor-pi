#!/bin/bash
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi
A=$(free -g | awk '/Mem/{print $7}'); while [ "$A" -lt 6 ]; do sleep 20; A=$(free -g | awk '/Mem/{print $7}'); done
uv run arena-check eval FieldSpecification.WickAlgebra.ι_timeOrderF_superCommuteF_eq_time $1 --json 2>&1 | python3 -c "
import sys,json
t=sys.stdin.read()
try:
  d=json.loads(t); m=d.get('metrics',d); print(m.get('tokens'),m.get('heartbeats'),m.get('estimated_proxy'),m.get('compiled')); print(str(d.get('errors',d.get('error','')))[:700])
except Exception: print(t[:1500])
"
