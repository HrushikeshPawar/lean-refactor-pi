#!/bin/bash
S=$(dirname "$(readlink -f "$0")")/../rows
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi
for r in fiber fund fsub inter; do
  echo "== $r (recorded: $(cat $S/$r/best.json))"
  flock /tmp/claude-1000/lean-compile-$r-V.lock uv run arena-check eval "$(cat $S/$r/row.txt)" $S/$r/best.lean --json 2>&1 | python3 -c "
import sys,json
t=sys.stdin.read()
try:
  d=json.loads(t)
  def f(o):
    if isinstance(o,dict):
      if 'estimated_proxy' in o: return o
      for v in o.values():
        r=f(v)
        if r: return r
  m=f(d); print('tokens',m['axes']['tokens']['value'],'hb',m['axes']['heartbeats']['value'],'proxy',m['estimated_proxy'])
except Exception: print('FAIL'); print(t[-600:])
"
done
