#!/usr/bin/env python3
"""Only way to compile candidates. Usage: try.py <row-dir> <lane D|R> <cand-file> "<idea>" """
import sys, os, re, json, time, fcntl, hashlib, difflib, subprocess, shutil, contextlib

REPO = "/mnt/SharedDrive/ActiveProjects/lean-refactor-pi"
CAP = 25
MIN_DIFF = 0.15
MIN_DIFF_NO_GROWTH = 0.05  # a redesign that is no longer than best.lean (e.g. rewriting the costliest step) needs less change
STUCK_N = 6

@contextlib.contextmanager
def flock(path):
    with open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)

def strip_comments(s):
    out, i, depth = [], 0, 0
    while i < len(s):
        if s.startswith("/-", i):
            depth += 1; i += 2; continue
        if depth and s.startswith("-/", i):
            depth -= 1; i += 2; out.append(" "); continue
        if depth:
            i += 1; continue
        if s.startswith("--", i):
            j = s.find("\n", i)
            i = len(s) if j < 0 else j
            continue
        out.append(s[i]); i += 1
    return "".join(out)

TOK = re.compile(r"[\w.'!?]+|:=|=>|<;>|\?_|\.\.|\S")
def tokens(s):
    return TOK.findall(strip_comments(s))

def proof_tokens(s):
    t = tokens(s)
    return t[t.index(":=") + 1:] if ":=" in t else t

def norm(s):
    return " ".join(tokens(s))

def load(p, default):
    try:
        with open(p) as f: return json.load(f)
    except Exception:
        return default

def save(p, o):
    tmp = p + ".tmp"
    with open(tmp, "w") as f: json.dump(o, f)
    os.replace(tmp, p)

def parse(out):
    """-> (tokens, hb, proxy, ok, first_error)"""
    def walk(o, key):
        if isinstance(o, dict):
            if key in o: return o
            for v in o.values():
                r = walk(v, key)
                if r: return r
        elif isinstance(o, list):
            for v in o:
                r = walk(v, key)
                if r: return r
    d = None
    try: d = json.loads(out)
    except Exception:
        m = re.search(r"^\s*\{.*\}\s*$", out, re.S | re.M)
        if m:
            try: d = json.loads(m.group(0))
            except Exception: pass
    toks = hb = proxy = None; ok = False; err = ""
    if d is not None:
        m = walk(d, "estimated_proxy")
        if m:
            proxy = m["estimated_proxy"]
            toks = m.get("axes", {}).get("tokens", {}).get("value", m.get("tokens"))
            hb = m.get("axes", {}).get("heartbeats", {}).get("value", m.get("heartbeats"))
        o = walk(d, "ok")
        ok = bool(o and o["ok"])
        t = walk(d, "tokens"); toks = toks if toks is not None else (t or {}).get("tokens")
        fe = walk(d, "first_error")
        if fe and fe.get("first_error"): err = str(fe["first_error"])
        if not err:
            dg = walk(d, "diagnostics")
            if dg and dg["diagnostics"]:
                x = dg["diagnostics"][0]
                err = x if isinstance(x, str) else (x.get("message") or x.get("text") or json.dumps(x))
        if not err:
            eh = walk(d, "error_headlines")
            if eh and eh["error_headlines"]: err = str(eh["error_headlines"][0])
    else:
        t = re.sub(r"[│┃]", " ", out)
        m = re.search(r"estimated_proxy\"?:?\s*([\d.]+)", t)
        if m: proxy = float(m.group(1))
        m = re.search(r"\bok\s+(True|False)", t); ok = bool(m and m.group(1) == "True")
        m = re.search(r"\btokens\s+(\d+)", t); toks = int(m.group(1)) if m else None
        m = re.search(r"\bheartbeat\s+(\d+)", t); hb = int(m.group(1)) if m else None
    if not err and not ok:
        for line in out.splitlines():
            if "error" in line.lower():
                err = line.strip(); break
        if not err: err = "no ok result (see compile output)"
    ok = ok and proxy is not None
    return toks, hb, proxy, ok, " ".join(err.split())[:200]


def log(rd, lane, kind, **details):
    """Append one machine-readable event to <rd>/progress.jsonl."""
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "epoch": int(time.time()), "lane": lane, "kind": kind, "details": details}
    with flock(os.path.join(rd, ".progress.lock")):
        with open(os.path.join(rd, "progress.jsonl"), "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def ledger(rd, lane, cname, idea, toks, hb, proxy, res):
    with open(os.path.join(rd, "ledger.md"), "a") as f:
        f.write(f"{time.strftime('%H:%M:%S')} | {lane} | {cname} | {idea.replace('|','/')} | {toks} | {hb} | {proxy} | {res}\n")

def reject(rd, lane, cname, idea, reason, msg, code):
    ledger(rd, lane, cname, idea, "-", "-", "-", f"REJECT {reason}: {msg}")
    log(rd, lane, "reject", reason=reason, cand=cname, idea=idea, msg=msg)
    print(msg); sys.exit(code)

def target_warnings(out):
    """Warnings the checker reports for the proof itself (from arena-check JSON), if any."""
    try: d = json.loads(out)
    except Exception:
        m = re.search(r"^\s*\{.*\}\s*$", out, re.S | re.M)
        try: d = json.loads(m.group(0)) if m else None
        except Exception: d = None
    found = []
    def walk(o):
        if isinstance(o, dict):
            dg = o.get("diagnostics")
            if isinstance(dg, list):
                for x in dg:
                    if isinstance(x, dict) and x.get("severity") in ("warning", "info") and x.get("proof_line") is not None:
                        found.append(f"proof line {x['proof_line']}: [{x['severity']}] " + " ".join(str(x.get("message", "")).split())[:300])
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    if d is not None: walk(d)
    return list(dict.fromkeys(found))

def main():
    if len(sys.argv) != 5:
        print(__doc__); sys.exit(2)
    rd, lane, cand, idea = sys.argv[1:]
    rd = os.path.abspath(rd); cand = os.path.abspath(cand); lane = lane.upper()
    if lane not in ("D", "R"):
        print("lane must be D or R"); sys.exit(2)
    if not os.path.isfile(cand):
        print(f"no such candidate file {cand}"); sys.exit(2)
    row = open(os.path.join(rd, "row.txt")).read().strip()
    text = open(cand).read()
    n = norm(text); h = hashlib.sha256(n.encode()).hexdigest()
    cname = os.path.basename(cand)
    state = os.path.join(rd, ".state.lock")
    tried = os.path.join(rd, "tried.jsonl")
    sj = os.path.join(rd, "streak.json")

    with flock(state):
        if os.path.exists(tried):
            for line in open(tried):
                e = json.loads(line)
                if e["hash"] == h:
                    reject(rd, lane, cname, idea, "DUPLICATE", f"DUPLICATE of {e['lane']}/{e['cand']} ({e['idea']})", 3)
        if lane == "R":
            b = proof_tokens(open(os.path.join(rd, "best.lean")).read())
            o = proof_tokens(open(os.path.join(rd, "proof.lean")).read())
            c = proof_tokens(text)
            d_best = 1 - difflib.SequenceMatcher(None, b, c, autojunk=False).ratio()
            d_orig = 1 - difflib.SequenceMatcher(None, o, c, autojunk=False).ratio()
            no_growth = len(c) <= len(b) and d_best >= MIN_DIFF_NO_GROWTH
            if max(d_best, d_orig) < MIN_DIFF and not no_growth:
                reject(rd, lane, cname, idea, "TOO_CLOSE",
                       f"TOO CLOSE: lane R (redesign) must change at least 15% of tokens versus EITHER best.lean OR the original proof.lean, or change at least 5% without growing past best.lean's length; you changed {d_best*100:.1f}% vs best.lean and {d_orig*100:.1f}% vs proof.lean at {len(c)} vs {len(b)} tokens. Use lane D for small trims.", 4)
        st = load(sj, {})
        ls = st.setdefault(lane, {"streak": 0, "compiles": 0})
        cap = load(os.path.join(rd, "shared.json"), {}).get("cap", CAP)
        if ls["compiles"] >= cap:
            reject(rd, lane, cname, idea, "CAP", f"CAP reached: lane {lane} used {cap} compiles", 5)
        ls["compiles"] += 1
        save(sj, st)
        with open(tried, "a") as f:
            f.write(json.dumps({"hash": h, "lane": lane, "cand": cname, "idea": idea}) + "\n")

    os.makedirs("/tmp/claude-1000", exist_ok=True)
    lock = f"/tmp/claude-1000/lean-compile-{row}-{lane}.lock"
    t0 = time.time()
    p = subprocess.run(["flock", lock, "uv", "run", "arena-check", "eval", row, cand, "--json"],
                       cwd=REPO, capture_output=True, text=True)
    out = p.stdout + "\n" + p.stderr
    toks, hb, proxy, ok, err = parse(out)
    res = f"PASS" if ok else f"FAIL: {err}"
    warns = target_warnings(out) if ok else []

    msgs = []
    with flock(state):
        bj = os.path.join(rd, "best.json")
        best = load(bj, {"proxy": -1})
        st = load(sj, {}); ls = st.setdefault(lane, {"streak": 0, "compiles": 0})
        new = ok and proxy > best["proxy"]
        log(rd, lane, "compile", cand=cname, idea=idea, ok=ok, tokens=toks, hb=hb, proxy=proxy,
            error=None if ok else err, warnings=len(warns), secs=round(time.time() - t0, 1))
        shared = load(os.path.join(rd, "shared.json"), {}).get("ideas")  # a swarm's common ideas log (no proof text)
        if shared:
            with flock(shared + ".lock"), open(shared, "a") as f:
                f.write(f"{time.strftime('%H:%M:%S')} | {os.path.basename(rd)} | {idea.replace('|','/')} | {toks} tok | {hb} hb | {proxy if ok else 'FAIL'}\n")
        if new:
            shutil.copyfile(cand, os.path.join(rd, "best.lean"))
            save(bj, {"tokens": toks, "hb": hb, "proxy": proxy, "lane": lane, "cand": cname, "idea": idea})
            ls["streak"] = 0
            msgs.append("NEW BEST")
            log(rd, lane, "newbest", cand=cname, idea=idea, tokens=toks, hb=hb, proxy=proxy, prev_proxy=best["proxy"])
        else:
            ls["streak"] += 1
            if ls["streak"] >= STUCK_N:
                msgs.append("STUCK: 6 attempts without a gain. Read progress.jsonl and ledger.md, run diag.py on best.lean, then pick an untried idea aimed at the costliest steps, or start over from the current best.lean.")
        save(sj, st)
        ledger(rd, lane, cname, idea, toks, hb, proxy, res)
    print(f"{res} | tokens={toks} hb={hb} proxy={proxy} (best proxy {max(best['proxy'], proxy if new else -1)})")
    for w in warns: print("WARNING " + w)
    for m in msgs: print(m)
    sys.exit(0 if ok else 1)

main()
