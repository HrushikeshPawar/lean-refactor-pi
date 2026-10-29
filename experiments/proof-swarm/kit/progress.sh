#!/bin/bash
# Compact live view; use: watch -n 30 ./progress.sh
exec python3 - "$(dirname "$(readlink -f "$0")")/../rows" <<'PY'
import sys, json, time, os
S = sys.argv[1]; now = time.time()
def ago(t):
    s = int(now - t)
    return f"{s//60}m{s%60:02d}s" if s >= 60 else f"{s}s"
for r in ("fiber", "fund", "fsub", "inter"):
    d = f"{S}/{r}"
    try: b = json.load(open(f"{d}/best.json"))
    except Exception: b = {}
    ev = []
    try:
        for l in open(f"{d}/progress.jsonl"):
            try: ev.append(json.loads(l))
            except Exception: pass
    except FileNotFoundError: pass
    print(f"== {r}  best: tok={b.get('tokens')} hb={b.get('hb')} proxy={b.get('proxy')} (lane {b.get('lane')})   {time.strftime('%H:%M:%S')}")
    print("  last events:")
    for e in ev[-5:]:
        x = e["details"]; k = e["kind"]
        if k == "compile": s = f"{'PASS' if x['ok'] else 'FAIL'} tok={x['tokens']} hb={x['hb']} proxy={x['proxy']} {x.get('error') or ''}"[:90]
        elif k == "reject": s = f"{x['reason']} {x['cand']}"
        elif k == "newbest": s = f"NEW BEST proxy={x['proxy']} tok={x['tokens']} hb={x['hb']}"
        else: s = f"{x.get('cand')} msgs={x.get('messages')} top={x.get('top')}"
        print(f"    {ago(e['epoch']):>7} ago  {e['lane']} {k:<8} {s}")
    print("  lane  tries pass rej diag  since-last")
    for L in "DR":
        le = [e for e in ev if e["lane"] == L]
        c = [e for e in le if e["kind"] == "compile"]
        p = sum(1 for e in c if e["details"]["ok"])
        rj = sum(1 for e in le if e["kind"] == "reject"); dg = sum(1 for e in le if e["kind"] == "diag")
        if le:
            idle = now - le[-1]["epoch"]; t = ago(le[-1]["epoch"]) + (" IDLE>10m" if idle > 600 else "")
        else: t = "no events"
        print(f"   {L}    {len(c):>4} {p:>4} {rj:>3} {dg:>4}  {t}")
PY
