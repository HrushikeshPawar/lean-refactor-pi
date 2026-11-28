"""Data for the report appendices: score by project, score against spend, search scale.

Usage: python paper/tools/appendix_data.py   (writes paper/review/appendix-data.json, prints a summary)
"""
import bisect
import collections
import json
import pathlib
import re
import statistics

ROOT = pathlib.Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs/pi-budget"
OFFICIAL_REF = json.loads((ROOT / "benchmark/derived/official-reference-final.json").read_text())


def records(path):
    if not path.exists():
        return
    for line in path.open():
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def readme_rows():
    block = (ROOT / "README.md").read_text().split("### Rows (sorted by score, descending)")[1]
    out = []
    for line in block.splitlines():
        if line.startswith("## "):
            break
        m = re.match(r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*(-?[\d.]+)\s*\|\s*(\d+) / (\d+)\s*\|\s*(\d+) / (\d+)\s*\|", line)
        if m:
            n, p, s, t, tr, h, hr = m.groups()
            out.append(dict(name=n, project=p, score=float(s), tok=int(t), tok_ref=int(tr), hb=int(h), hb_ref=int(hr)))
    assert len(out) == 60
    return out


def by_project(rows):
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["project"]].append(r)
    out = []
    for p, rs in groups.items():
        out.append(dict(project=p, n=len(rs), score=statistics.mean(r["score"] for r in rs),
                        tok_red=statistics.mean(100 * (1 - r["tok"] / r["tok_ref"]) for r in rs),
                        hb_red=statistics.mean(100 * (1 - r["hb"] / r["hb_ref"]) for r in rs),
                        lo=min(r["score"] for r in rs), hi=max(r["score"] for r in rs)))
    return sorted(out, key=lambda x: (-x["n"], -x["score"]))


def curve(run):
    """Best measured score against cumulative spend, for one final-harness run."""
    settles = sorted((d["ts"] / 1000, float(d["spent_usd"])) for d in records(run / "cost-ledger.jsonl")
                     if d.get("kind") == "settle" and d.get("spent_usd") is not None)
    if not settles:
        return None
    ts = [t for t, _ in settles]
    cum = [s for _, s in settles]
    total = cum[-1]
    name = next((d.get("theorem") for d in records(run / "ledger.jsonl") if d.get("kind") == "init"), None)
    ref = OFFICIAL_REF.get(name)
    points, seen, best = [], set(), None
    for d in records(run / "ledger.jsonl"):
        if d.get("kind") != "evaluation" or d.get("proof_id") in seen:
            continue
        r = d.get("result") or {}
        if not (r.get("ok") and r.get("tokens") is not None and r.get("heartbeat") is not None):
            continue
        seen.add(d["proof_id"])
        if ref is None:
            ref = (r.get("reference_tokens"), r["heartbeat"]) if d.get("key") == "reference-measurement" else None
            if ref is None:
                continue
        score = (100 * (1 - r["tokens"] / ref[0]) + 100 * (1 - r["heartbeat"] / ref[1]) + 100) / 3
        if best is None or score > best + 1e-9:
            best = score
            i = bisect.bisect_right(ts, d["ts"])
            points.append((cum[i - 1] if i else 0.0, score))
    if len(points) < 2:
        return None
    return dict(run=run.name, theorem=name, total=total, points=points)


def share_at(c, frac):
    """Share of the run's final gain over its first measured score reached by `frac` of its spend."""
    first, last = c["points"][0][1], c["points"][-1][1]
    if last <= first:
        return None
    reached = max(s for usd, s in c["points"] if usd <= frac * c["total"] or s == first)
    return (reached - first) / (last - first)


def spent(run):
    try:
        return float(json.loads((run / "cost.json").read_text()).get("spent_usd") or 0)
    except (OSError, ValueError):
        return 0.0


def scale():
    """Development runs that called a real model (spend above zero); scripted fake-model runs are left out."""
    runs = [r for r in RUNS.iterdir() if (r / "ledger.jsonl").exists() and spent(r) > 0]
    kinds, nodes, requests, delegations, models, usd = collections.Counter(), 0, 0, 0, collections.Counter(), 0.0
    problems, stamps = set(), []
    for run in runs:
        ids = set()
        for d in records(run / "ledger.jsonl"):
            k = d.get("kind") or d.get("type")
            kinds[k] += 1
            if k == "evaluation" and (d.get("proof_id") or d.get("candidate_id")):
                ids.add(d.get("proof_id") or d.get("candidate_id"))
            if k == "init" and d.get("theorem"):
                problems.add(d["theorem"])
            if isinstance(d.get("ts"), (int, float)):
                stamps.append(d["ts"])
            delegations += k == "delegation"
        nodes += len(ids)
        requests += sum(1 for d in records(run / "cost-ledger.jsonl") if d.get("kind") == "settle")
        try:
            models[json.loads((run / "run-config.json").read_text()).get("model") or "unknown"] += 1
        except (OSError, ValueError):
            models["unknown"] += 1
        usd += spent(run)
    import datetime
    day = lambda s: datetime.datetime.fromtimestamp(s if s < 1e11 else s / 1000, datetime.UTC).date().isoformat()
    return dict(runs=len(runs), problems=len(problems), evaluations=kinds["evaluation"], nodes=nodes,
                model_requests=requests, delegations=delegations, models=dict(models.most_common()),
                spend_usd=round(usd, 2), first=day(min(stamps)), last=day(max(stamps)))


def main():
    rows = readme_rows()
    projects = by_project(rows)
    manifest = [json.loads(l) for l in (ROOT / "runs/submission/full-p14/manifest.jsonl").open()]
    final_runs = sorted({ROOT / "runs" / m["origin"]["run_dir"] for m in manifest
                         if (m.get("origin") or {}).get("run_dir")
                         and json.loads((ROOT / "runs" / m["origin"]["run_dir"] / "run-config.json").read_text()).get("run_schema") == "v10"}
                        if True else [])
    curves = [c for c in (curve(r) for r in final_runs) if c]
    shares = {f: [s for s in (share_at(c, f) for c in curves) if s is not None] for f in (0.1, 0.25, 0.5, 0.75)}
    out = dict(projects=projects, curves=curves,
               share_median={str(f): statistics.median(v) for f, v in shares.items()},
               share_n=len(shares[0.5]), scale=scale())
    (ROOT / "paper/review/appendix-data.json").write_text(json.dumps(out, indent=1))
    for p in projects:
        print(f"{p['project']:14}{p['n']:3}{p['score']:7.2f}{p['tok_red']:7.1f}{p['hb_red']:7.1f}{p['lo']:7.2f}{p['hi']:7.2f}")
    print("curves", len(curves), "share median", out["share_median"], "n", out["share_n"])
    print("scale", out["scale"])


if __name__ == "__main__":
    main()
