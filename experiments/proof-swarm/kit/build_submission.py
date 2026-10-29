import json,re
from pathlib import Path
S=Path(__file__).resolve().parent.parent/"history"; R=Path(__file__).resolve().parents[3]; B=R/"runs/pi-budget/v9-submission-b"; D=R/"runs/pi-budget/v10-submission-a"
new={
"Cslib.SKI.parallelReduction_diamond":("breakthrough/ski/opus-best.lean","ski",81.11,130,342,"opus breakthrough"),
"Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema":("swarm2/em/best.lean","em",86.99,287,4885,"swarm2 em"),
"FieldSpecification.WickAlgebra.ι_timeOrderF_superCommuteF_eq_time":("swarm2/wick/best.lean","wick",85.14,321,7687,"swarm2 wick"),
"CallElimCorrect.substOldPostSubset":("swarm/subst/best.lean","subst",88.82,43,1025,"swarm subst"),
}
for k,v in new.items():
    r=json.loads((S/"v10eval"/(v[1]+".json")).read_text()); assert r["ok"] and all(c["passed"] for c in r["compat"].values()) and r["local_proxy"]==v[2] and r["tokens"]==v[3] and r["heartbeat"]==v[4]
rows=[json.loads(l) for l in open(B/"submission.jsonl")]
scores=json.load(open(B/"scores.json"))
man=open(B/"MANIFEST.md").read()
old={}
for l in man.splitlines():
    m=re.match(r"\| (.+?) \| (.+?) \| ([\d.]+) \| ([+-][\d.]+) \| (\S+) \| (\S+) \|",l)
    if m: old[m[1]]=m
for r in rows:
    if r["name"] in new: r["proof"]=(S/new[r["name"]][0]).read_text().rstrip("\n")
with open(D/"submission.jsonl","w") as f:
    for r in rows: f.write(json.dumps(r,ensure_ascii=False)+"\n")
for k,v in new.items(): scores[k]={"proxy":v[2],"source":f"{v[5]} (claude-opus, full-mode checked)"}
json.dump(scores,open(D/"scores.json","w"),indent=1,ensure_ascii=False); open(D/"scores.json","a").write("\n")
tot=sum(s["proxy"] for s in scores.values()); print(len(rows),len(scores),tot,tot/15)
lines=["# Submission manifest","",f"Projected mean: {tot/15:.2f} (sum {tot:.2f} over 15 rows). 4 row(s) changed from v9-submission-b (90.89), listed first. Full-mode eval passed on every listed toolchain for each changed row.","","| Row | Source | Proxy (old -> new) | Tokens (old -> new) | HB (old -> new) | Compat |","|---|---|---|---|---|---|"]
for k,v in new.items():
    m=old[k]; lines.append(f"| {k} | {v[5]} | {m[3]} -> {v[2]} | {m[5]} -> {v[3]} | {m[6]} -> {v[4]} | pass (full) |")
for k in scores:
    if k not in new: lines.append(f"| {k} | baseline (v9-submission-b) | {scores[k]['proxy']} | - | - | - |")
lines+=["","Changed-row proofs were not produced by a paid arena run; no spend is attributed. Not uploaded."]
open(D/"MANIFEST.md","w").write("\n".join(lines)+"\n")
