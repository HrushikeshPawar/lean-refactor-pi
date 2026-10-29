import json,sys
sys.path.insert(0,'vendor/lean-refactor/lean_refactor/cc_agent/tools')
import check_proof as c
for l in open('benchmark/original/warmup.jsonl'):
    r=json.loads(l)
    full=c._proof_length(r['src']); stmt=r['statement']
    print(f"{r['name'][:45]:45} ref={r['proof_length']} counter(src)={full} diff={full-r['proof_length']}")
    if full!=r['proof_length']: print(repr(stmt[-300:]))
