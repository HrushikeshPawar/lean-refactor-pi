import json,sys
sys.path.insert(0,'vendor/lean-refactor/lean_refactor/cc_agent/tools')
import check_proof as c
from arena import engine
for l in open('runs/pi-budget/v9-submission-b/submission.jsonl'):
    r=json.loads(l); row=engine.problem(r['name'])
    p=r['proof']
    off=c._proof_length(p); loc=engine._proof_length(p,row['statement'])
    ref=row.get('proof_length')
    print(f"{r['name'][:40]:40} official_full={off} local={loc} ref={ref} keep={loc/ref:.2%} stmt_starts={p.startswith(row['statement'])}")
