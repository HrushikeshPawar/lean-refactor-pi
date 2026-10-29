import json
from arena.package import load_manifest
from arena.submit.gates import static_gate
m=load_manifest(); bad=0
for l in open("runs/pi-budget/v10-submission-a/submission.jsonl"):
    d=json.loads(l); r=static_gate(m[d["name"]],d["proof"]); print(d["name"][:50],r); bad+=bool(r)
print("bad",bad)
