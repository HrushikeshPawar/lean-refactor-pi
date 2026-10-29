"""From-scratch swarm on one theorem: 4 directions x 2 CLIs, one dir per agent.
Usage (repo root): uv run --no-sync python experiments/proof-swarm/fresh/setup.py <kit-row-key> <run-name>"""
import json, os, sys
from arena import vendor

HERE = os.path.dirname(os.path.abspath(__file__)); KIT = os.path.join(os.path.dirname(HERE), "kit")
key, run = sys.argv[1:3]
meta = json.load(open(f"{KIT}/meta.json"))[key]; row = meta["row"]
statement = vendor.benchmark().BENCHMARK[row]["statement"].rstrip()
context = open(f"{KIT}/heads/{key}.head.lean").read().replace("-- DIAG_OPTS\n", "")
rates = meta["rates"]
DIRECTIONS = {
    "a1": "Explicit first: write a complete, plain proof that names everything it uses, get it to compile, then shrink it step by step.",
    "a2": "Strong calls: aim for the fewest tactic calls; let powerful tactics do the work, then cut the heartbeats they cost.",
    "a3": "Terms: write as much of the proof as possible as term-style expressions (anonymous constructors, function applications) instead of tactic scripts.",
    "a4": "Shape first: before writing any closing steps, find the way of splitting the goal that leaves the fewest distinct goals, then close them all the same way.",
}
TPL = open(f"{HERE}/PROMPT.tpl").read()
for cli in ("agy", "grok"):
    os.makedirs("/tmp/fresh-swarm", exist_ok=True)
    ideas = f"/tmp/fresh-swarm/{run}-{cli}-ideas.md"
    open(ideas, "a").close()
    for agent, direction in DIRECTIONS.items():
        d = f"{HERE}/{run}/{cli}/{agent}"; os.makedirs(d, exist_ok=True)
        open(f"{d}/row.txt", "w").write(row + "\n")
        open(f"{d}/statement.lean", "w").write(statement + " := by\n  sorry\n")
        open(f"{d}/context.lean", "w").write(context)
        json.dump({"ideas": ideas, "cap": 40}, open(f"{d}/shared.json", "w"))
        open(f"{d}/PROMPT.md", "w").write(TPL.format(
            row=row, D=d, K=KIT, ideas=ideas, rates=json.dumps(rates), direction=direction, agent=agent,
            srcfile=meta["file"], ws=meta["ws"]))
    print(cli, "->", f"{HERE}/{run}/{cli}", ideas)
