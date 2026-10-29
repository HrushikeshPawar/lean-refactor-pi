#!/bin/bash
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi
free -g | sed -n 2p
uv run arena-check eval Cslib.CCS.bisimilarity_congr_choice $1 --json 2>&1 | python3 -c "
import sys,json
t=sys.stdin.read()
try:
  d=json.loads(t)
except Exception: print(t[:3000]); sys.exit()
def find(o,k):
  if isinstance(o,dict):
    for kk,v in o.items():
      if kk==k: yield v
      yield from find(v,k)
  elif isinstance(o,list):
    for v in o: yield from find(v,k)
print('metrics',list(find(d,'metrics')))
for m in find(d,'diagnostics'):
  for x in m: print(str(x.get('message',x))[:int(sys.argv[1]) if len(sys.argv)>1 else 1500])
" 1500
