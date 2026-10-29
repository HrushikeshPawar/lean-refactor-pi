#!/bin/bash
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi
while [ "$(free -g | awk '/Mem/{print $7}')" -lt 6 ]; do sleep 20; done
ROW=Core.InitsUpdatesComm; uv run arena-check eval Core.InitsUpdatesComm "$1" --json 2>&1 | python3 -c "
import sys,json
t=sys.stdin.read()
d=json.loads(t[t.index('{'):])
c=d.get('compat',{})
c=list(c.values())[0] if c else {}
print('tok',d.get('tokens'),'hb',d.get('heartbeat'),'proxy',d.get('local_proxy'),'pass',c.get('passed'),str(d.get('error',''))[:200])
for x in c.get('diagnostics',[])[:3]: print(x['message'][:700])
"
