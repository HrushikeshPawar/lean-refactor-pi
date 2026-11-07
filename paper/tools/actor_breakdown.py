"""Per-role breakdown over the runs behind the submitted proofs.

For every origin run in a submission manifest: spend by role, attempts, new bests,
and the token, heartbeat and score gains of each new best, credited to the role
whose job wrote the node. Usage: python paper/tools/actor_breakdown.py runs/submission/full-p14
"""
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OFFICIAL_REF = json.loads((ROOT / "benchmark/derived/official-reference-final.json").read_text())


def records(path):
    if not path.exists():
        return
    for line in path.open():
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def kind(d):
    return d.get("kind") or d.get("type")


def analyse(run, problem=None):
    job_scope, actor_scope = {}, {}
    author, evals = {}, {}
    currents, ref_tokens, ref_hb = [], None, None
    for d in records(run / "ledger.jsonl"):
        k = kind(d)
        if k == "delegation":
            scope = d.get("scope") or "unknown"
            if scope == "island":
                scope = {"tokens": "token island", "heartbeats": "heartbeat island"}.get(d.get("objective"), "family island")
            job_scope[d.get("job_id")] = scope
            if d.get("worker_actor_id"):
                actor_scope[d["worker_actor_id"]] = scope
        pid = d.get("proof_id") or d.get("candidate_id")
        if k in ("attempt", "candidate") and pid and pid not in author:
            if d.get("actor_id") or d.get("job_id") or d.get("actor"):
                author[pid] = (d.get("actor_id") or d.get("actor"), d.get("job_id"))
        elif k == "evaluation" and pid:
            r = d.get("result") or {}
            if r.get("ok") and r.get("tokens") is not None:
                hb = r.get("heartbeat")
                if hb is None:
                    hb = next((v.get("heartbeats") for v in (r.get("compat") or {}).values() if v.get("passed")), None)
                if hb is not None:
                    evals.setdefault(pid, (r["tokens"], hb))
                    ref_tokens = ref_tokens or r.get("reference_tokens")
                    if d.get("key") == "reference-measurement":
                        ref_hb = hb
        elif k == "current" and d.get("proof_id"):
            currents.append(d["proof_id"])

    def role(proof_id):
        actor, job = author.get(proof_id, (None, None))
        if actor == "sol":
            return "Sol"
        if job in job_scope:
            return job_scope[job]
        if actor in actor_scope:
            return actor_scope[actor]
        return "unattributed"

    if problem in OFFICIAL_REF:
        ref_tokens, ref_hb = OFFICIAL_REF[problem]
    if ref_hb is None:  # older ledgers have no reference-measurement key: the reference is the node with the reference's tokens
        ref_hb = next((hb for tok, hb in evals.values() if tok == ref_tokens), None)
    gains = collections.defaultdict(collections.Counter)
    order = list(evals)  # first full evaluation of each node, in ledger order
    best = None
    for pid in order:
        tok, hb = evals[pid]
        if not (ref_tokens and ref_hb):
            break
        t_pts, h_pts = (ref_tokens - tok) * 100 / ref_tokens / 3, (ref_hb - hb) * 100 / ref_hb / 3
        if best is None:
            best = (t_pts, h_pts)
            continue
        if t_pts + h_pts > sum(best) + 1e-9:
            g = gains[role(pid)]
            g["new_bests"] += 1
            g["token_pts"] += t_pts - best[0]
            g["hb_pts"] += h_pts - best[1]
            g["score_pts"] += t_pts + h_pts - sum(best)
            best = (t_pts, h_pts)

    attempts = collections.Counter(role(p) for p in author)
    spend = collections.Counter()
    cost = json.loads((run / "cost.json").read_text()) if (run / "cost.json").exists() else {}
    for job, usd in (cost.get("by_job") or {}).items():
        spend[job_scope.get(job, "Sol" if job in (None, "", "sol", "null") else "unattributed")] += float(
            usd if not isinstance(usd, dict) else usd.get("usd", usd.get("spent_usd", 0))
        )
    spend["Sol"] += float((cost.get("by_actor") or {}).get("sol", 0))
    best = (json.loads((run / "result.json").read_text()).get("best") or {}) if (run / "result.json").exists() else {}
    return dict(spend=spend, attempts=attempts, gains=gains, final=role(best.get("proof_id")),
                by_actor=cost.get("by_actor"), by_job=cost.get("by_job"))


def theorem_of(run):
    for d in records(run / "ledger.jsonl"):
        if kind(d) == "init":
            return d.get("theorem")
        break
    if (run / "result.json").exists():
        return json.loads((run / "result.json").read_text()).get("theorem")
    return None


def schema(run):
    for d in records(run / "ledger.jsonl"):
        return d.get("run_schema")
    return None


def best_score(run):
    if (run / "result.json").exists():
        return (json.loads((run / "result.json").read_text()).get("best") or {}).get("score") or 0
    return 0


def main(sub):
    """Each problem's origin run when its ledger can be read, else its best-scoring readable run on disk."""
    by_theorem = collections.defaultdict(list)
    for run in (ROOT / "runs" / "pi-budget").iterdir():
        if run.is_dir() and (run / "ledger.jsonl").exists():
            by_theorem[theorem_of(run)].append(run)
    out = []
    for line in open(pathlib.Path(sub) / "manifest.jsonl"):
        d = json.loads(line)
        rd = (d.get("origin") or {}).get("run_dir")
        origin = ROOT / "runs" / rd if rd and (ROOT / "runs" / rd).is_dir() else None
        others = sorted((r for r in by_theorem.get(d["name"], []) if r != origin), key=best_score, reverse=True)
        chosen = None
        tried = [("origin", origin)] * bool(origin) + [("best available", r) for r in others]
        tried.sort(key=lambda t: schema(t[1]) != "v10")  # stable: the origin, then the best runs, final harness first
        for source, run in tried:
            result = analyse(run, d["name"])
            if result["gains"]:
                chosen = dict(problem=d["name"], run=str(run.relative_to(ROOT)), source=source, schema=schema(run), **result)
                break
        out.append(chosen or dict(problem=d["name"], run=None, source="none", spend={}, attempts={}, gains={}, final=None))
    json.dump(out, sys.stdout, default=lambda o: dict(o), indent=1)
    summarise(out)


def summarise(out):
    spend, attempts, gains, final = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()
    out = [x for x in out if x["gains"]]
    for x in out:
        spend.update(x["spend"]); attempts.update(x["attempts"]); final[x["final"]] += 1
        for r, g in x["gains"].items():
            gains[r].update(g)
    total = sum(spend.values())
    roles = sorted(set(spend) | set(attempts) | set(gains), key=lambda r: -spend[r])
    print(f"\n{len(out)} runs, spend {total:.2f}", file=sys.stderr)
    print(f"{'role':18}{'spend%':>8}{'attempts':>10}{'bests':>7}{'tok pts':>9}{'hb pts':>9}{'score':>8}{'final':>7}", file=sys.stderr)
    for r in roles:
        g = gains[r]
        print(f"{r:18}{100*spend[r]/total:8.1f}{attempts[r]:10}{g['new_bests']:7}{g['token_pts']:9.1f}{g['hb_pts']:9.1f}{g['score_pts']:8.1f}{final[r]:7}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1])
