"""Add a row to the swarm: rows/<key>/ with proof.lean and best.lean from a submission, the diag head file,
and its meta.json entry. Usage (repo root): uv run --no-sync python experiments/proof-swarm/kit/add_row.py <key> <row> <submission.jsonl>
Then score the baseline into best.json and run gen_prompts.py."""
import json, os, re, sys
from arena import engine, scoring, vendor

KIT = os.path.dirname(os.path.abspath(__file__)); ROWS = os.path.join(os.path.dirname(KIT), "rows")
key, row, sub = sys.argv[1:4]
proof = next(json.loads(l)["proof"] for l in open(sub) if json.loads(l)["name"] == row)
info = vendor.benchmark().BENCHMARK[row]
ver, commit = engine.measure_version(info)
ws = str(engine.workspace(info, ver, commit)); src = os.path.join(ws, info["file_path"])
lines = open(src).read().split("\n")[: int(info["start_line"]) - 1]
# The diag options must sit before any doc comment / attribute / `... in` lines that belong to the theorem.
cut = len(lines)
while cut and (lines[cut - 1].strip() == "" or re.match(r"\s*(/--|-/|@\[|set_option .* in$|open .* in$|.*-/$)", lines[cut - 1])):
    cut -= 1
# a multi-line doc comment: walk back to its opening /--
tail = "\n".join(lines[cut:])
if "-/" in tail and "/--" not in tail and "/-" not in tail.replace("-/", ""):
    while cut and "/-" not in lines[cut]:
        cut -= 1
# a module doc (/-! ... -/) is its own command and must stay before the options
while cut < len(lines) and lines[cut].lstrip().startswith("/-!"):
    while not lines[cut].rstrip().endswith("-/"):
        cut += 1
    cut += 1
head = "\n".join(lines[:cut] + ["", "-- DIAG_OPTS"] + lines[cut:]) + "\n"
os.makedirs(f"{KIT}/heads", exist_ok=True); open(f"{KIT}/heads/{key}.head.lean", "w").write(head)
d = f"{ROWS}/{key}"; os.makedirs(d, exist_ok=True)
for f in ("proof.lean", "best.lean"): open(f"{d}/{f}", "w").write(proof.rstrip("\n") + "\n")
open(f"{d}/row.txt", "w").write(row + "\n")
meta = json.load(open(f"{KIT}/meta.json"))
meta[key] = {"row": row, "ws": ws, "file": src, "rates": scoring.exchange_rates(row, 1), "ver": ver}
json.dump(meta, open(f"{KIT}/meta.json", "w"), indent=1)
print(key, ver, ws, src, "head lines", head.count("\n"), "tail:", lines[cut:])
