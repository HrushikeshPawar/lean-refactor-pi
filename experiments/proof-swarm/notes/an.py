import json,re,collections
from ct import m,L
rows={}
for l in open("/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/runs/pi-budget/v9-submission-b/submission.jsonl"):
    r=json.loads(l); rows[r["name"]]=r["proof"]
KEY={"ski":"Cslib.SKI.parallelReduction_diamond","em":"Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema","ccs":"Cslib.CCS.bisimilarity_congr_choice","wick":"FieldSpecification.WickAlgebra.ι_timeOrderF_superCommuteF_eq_time"}
def toks(p):
    t=m._remove_comments(p); a,b=m._return_theorem_to_prove_mathlib_style(t); body=t[b:]
    out=[]
    for line in body.splitlines():
        tk="";ts=[]
        for ch in line:
            if ch==" ":
                if tk: ts.append(tk);tk=""
            elif ch.isalnum() or ch in "._'": tk+=ch
            else:
                if tk: ts.append(tk);tk=""
                ts.append(ch)
        if tk: ts.append(tk)
        s=" ".join(ts)
        for o in [":=","!=","&&","-.","->","←","..","...","::",":>","<;>",";;","==","||","=>","<=",">=","⁻¹","?_"]:
            s=s.replace(" ".join(o),o)
        out+= s.split(" ")
    return out
def cls(t):
    if t in "()[]{}⟨⟩": return "bracket"
    if t in (",",";",":","·",".") : return "punct "+t
    if re.match(r"^[\w.'_]+$",t): return "ident/num"
    return "symbol"
if __name__=="__main__":
    for k,n in KEY.items():
        p=rows[n]; ts=toks(p); print(k,len(ts),L.__name__ and m._proof_length(p))
        c=collections.Counter(cls(t) for t in ts); print(" ",dict(c.most_common()))
        print(" top sym",collections.Counter(t for t in ts if cls(t)!="ident/num").most_common(12))
        print(" chars/token",len(p)/len(ts))
