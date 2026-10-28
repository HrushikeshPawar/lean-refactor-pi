#!/usr/bin/env python3
"""Score `compile` drafts of replayed turns per source (deepseek baseline + model run dirs) with the harness's fast check.

Each distinct draft is normalized like the compile tool does (campaign.normalize_draft), then scored with
`arena eval <theorem> <file> --mode fast --json`; score = metrics.estimated_proxy (fast mode assumes full compat).
Cache: runs/qwen-replay/compile-cache.json keyed by sha256 of the draft text. Output: runs/qwen-replay/compare.md.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
THEOREM = "Cslib.SKI.parallelReduction_diamond"
CACHE = ROOT / "runs/qwen-replay/compile-cache.json"
OUT = ROOT / "runs/qwen-replay/compare.md"


def parse(args):
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            return None
    return args if isinstance(args, dict) else None


def calls_of(response):
    try:
        msg = response["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return []
    return [{"name": c["function"]["name"], "args": c["function"].get("arguments")} for c in msg.get("tool_calls") or []]


def drafts_of(calls):
    """Return (drafts, unscored) over the compile calls of one turn."""
    drafts, unscored = [], 0
    for c in calls:
        if c["name"] != "compile":
            continue
        a = parse(c["args"])
        d = a.get("drafts") if a else None
        if isinstance(d, list) and d:
            drafts += [x for x in d if isinstance(x, str) and x.strip()]
        else:
            unscored += 1  # splice/fill/merge/malformed: needs the original run's graph, not replayable here
    return drafts, unscored


def score(text, normalize):
    key_text = normalize(text)
    t0 = time.time()
    with tempfile.NamedTemporaryFile("w", suffix=".lean", delete=False) as f:
        f.write(key_text)
    try:
        p = subprocess.run(["uv", "run", "arena", "eval", THEOREM, f.name, "--mode", "fast", "--json"],
                           capture_output=True, text=True, cwd=ROOT, timeout=900)
        d = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001
        return {"error": f"eval failed: {e!r}"[:200], "seconds": round(time.time() - t0, 1)}
    finally:
        Path(f.name).unlink(missing_ok=True)
    r = {"seconds": round(time.time() - t0, 1)}
    if not d.get("ok"):
        r["error"] = str(d.get("error", ""))[:300]
        return r
    m = d.get("metrics", {})
    r.update(compiled=bool(m.get("compiled")), tokens=d.get("tokens"), heartbeats=d.get("heartbeat"),
             score=m.get("estimated_proxy"))
    if not r["compiled"]:
        for c in d.get("compat", {}).values():
            diags = [x for x in c.get("diagnostics", []) if x.get("severity") == "error"]
            if diags:
                r["error"] = diags[0]["message"].splitlines()[0][:200]
                break
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--payloads", required=True)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--jobs", type=int, default=2)
    o = ap.parse_args()
    from arena.campaign import normalize_draft

    def normalize(t):
        return normalize_draft(THEOREM, t)

    payloads = json.load(open(o.payloads))
    ids = [p["id"] for p in payloads]
    calls = {"deepseek": {p["id"]: [{"name": c["name"], "args": c["args"]} for c in p["original_calls"]] for p in payloads}}
    for r in o.runs:
        rows = {}
        for line in open(Path(r) / "results.jsonl"):
            x = json.loads(line)
            rows[x["id"]] = calls_of(x.get("response"))
        calls[Path(r).name] = rows
    sources = list(calls)
    dr = {s: {i: drafts_of(calls[s].get(i, [])) for i in ids} for s in sources}

    cache = json.load(open(CACHE)) if CACHE.exists() else {}
    h = lambda t: hashlib.sha256(t.encode()).hexdigest()  # noqa: E731
    todo = {}
    for s in sources:
        for i in ids:
            for t in dr[s][i][0]:
                if h(t) not in cache:
                    todo[h(t)] = t
    print(f"{len(todo)} drafts to score ({sum(len(dr[s][i][0]) for s in sources for i in ids)} total)", file=sys.stderr)

    def work(item):
        k, t = item
        res = score(t, normalize)
        cache[k] = res
        CACHE.write_text(json.dumps(cache, indent=0))
        print(f"  {k[:8]} {res}", file=sys.stderr)

    with ThreadPoolExecutor(o.jobs) as ex:
        list(ex.map(work, todo.items()))

    def rank(r):  # higher better: compiled first, then score
        return (1, r["score"]) if r.get("compiled") else (0, 0)

    def best(rs):
        ok = [r for r in rs if r.get("compiled")]
        return max(ok, key=lambda r: r["score"]) if ok else None

    L = ["# Compile comparison", "", f"Theorem {THEOREM}; fast check, score = estimated proxy (assumes full compat). "
         "Cell = n drafts / n compiling / best score (tokens, heartbeats).", ""]
    L += ["| turn | " + " | ".join(sources) + " |", "|---|" + "---|" * len(sources)]
    res = {s: {} for s in sources}
    for i in ids:
        row = []
        any_c = False
        for s in sources:
            ds, uns = dr[s][i]
            rs = [cache[h(t)] for t in ds]
            res[s][i] = rs
            any_c |= bool(ds) or bool(uns)
            b = best(rs)
            cell = f"{len(ds)}/{sum(bool(r.get('compiled')) for r in rs)}" if ds else "-"
            if b:
                cell += f"/{b['score']} ({b['tokens']}t, {b['heartbeats']}hb)"
            if uns:
                cell += f" +{uns} unscored op"
            row.append(cell)
        if any_c:
            L.append(f"| {i} | " + " | ".join(row) + " |")
    L += ["", "## Totals", "", "| source | drafts | compiling | rate | vs deepseek best (beat/tie/lose) | tool-name agreement (20 turns) | mean lean s/draft |", "|---|---|---|---|---|---|---|"]
    for s in sources:
        allr = [r for i in ids for r in res[s][i]]
        n, c = len(allr), sum(bool(r.get("compiled")) for r in allr)
        w = t_ = l = 0
        for i in ids:
            if not dr["deepseek"][i][0]:
                continue
            a, b = rank(best(res[s][i]) or {}), rank(best(res["deepseek"][i]) or {})
            w += a > b; t_ += a == b; l += a < b
        agree = sum({x["name"] for x in calls[s].get(i, [])} == {x["name"] for x in calls["deepseek"][i]} for i in ids)
        secs = [r.get("seconds", 0) for r in allr]
        L.append(f"| {s} | {n} | {c} | {c / n:.0%} | " if n else f"| {s} | 0 | 0 | - | ")
        L[-1] += (f"{w}/{t_}/{l} | {agree}/{len(ids)} | {sum(secs) / len(secs):.1f} |" if n else
                  f"{w}/{t_}/{l} | {agree}/{len(ids)} | - |")
    L += ["", "## First error of non-compiling drafts", ""]
    for i in ids:
        for s in sources:
            for k, r in enumerate(res[s][i], 1):
                if not r.get("compiled"):
                    L.append(f"- {i} [{s} d{k}]: {r.get('error', '?')}")
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
