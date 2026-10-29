#!/usr/bin/env python3
"""Lean diagnostics for a candidate proof. Usage: diag.py <row-dir> <cand-file> [lane D|R]
Prints (i) per-tactic heartbeat profile (top 8, the top 3 split by kind of work: instance search, unification, simp, reduction, elaboration), (ii) goal count after each proof line,
(iii) all warnings/info messages (linters, 'Try this', simp? suggestions)."""
import sys, os, re, json, time, subprocess, fcntl, tempfile, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
# row -> (head file, workspace), one entry per row in meta.json; heads/<key>.head.lean is the source file up to the theorem
HEADS = {m["row"]: (f"{key}.head.lean", m["ws"]) for key, m in json.load(open(os.path.join(HERE, "meta.json"))).items()}
WS = None  # set in main from the row
TOPN = 8

def norm_ws(s): return re.sub(r"\s+", "", s)

def wait_mem(minimum=5, limit=300):
    t = time.time()
    while time.time() - t < limit:
        try:
            avail = int(subprocess.check_output("free -g | awk '/Mem/{print $7}'", shell=True))
        except Exception: return
        if avail >= minimum: return
        time.sleep(10)

def profile(path, off, cand_lines, cand_text):
    """-> (total_hb, [(excl_hb, incl_hb, linenos, text)], raw_ok)"""
    out = subprocess.run(["lake", "env", "lean", path], cwd=WS, capture_output=True, text=True)
    txt = out.stdout + out.stderr
    # source stream without whitespace, with line map
    flat, lmap = [], []
    for i, l in enumerate(cand_lines, 1):
        for ch in l:
            if not ch.isspace(): flat.append(ch); lmap.append(i)
    flat = "".join(flat)
    hdr = re.compile(r"^(\s*)\[([\w.]+)\] \[(\d+(?:\.\d+)?)\] (\S+) ?(.*)$")
    entries = []  # (indent, cat, cost, textlines)
    for line in txt.splitlines():
        m = hdr.match(line)
        if m: entries.append([len(m.group(1)), m.group(2), float(m.group(3)), [m.group(5)]])
        elif entries and line.startswith(" "): entries[-1][3].append(line.strip())
    seen = {}
    stack = []   # [indent, tactic record or None, cost, children cost, category]
    tacs = []
    total = 0

    def close(item):
        # the entry's own heartbeats (minus nested entries) go to the innermost tactic step around it, by category
        ind_, rec_, cost_, kids_, cat_ = item
        owner = rec_ or next((s[1] for s in reversed(stack) if s[1] is not None), None)
        if owner is not None:
            kind = _kind(cat_)
            owner["cats"][kind] = owner["cats"].get(kind, 0) + max(cost_ - kids_, 0)
        if stack: stack[-1][3] += cost_

    for ind, cat, cost, tl in entries:
        while stack and stack[-1][0] >= ind: close(stack.pop())
        cur = next((s[1] for s in reversed(stack) if s[1] is not None), None)
        rec = None
        if cat == "Elab.step" and tl[0].strip() and not tl[0].startswith("expected type"):
            body = norm_ws("".join(tl))
            key = body[:40]
            if len(key) >= 3 and (cur is None or cur["key"] != key):
                pos = [m.start() for m in re.finditer(re.escape(key), flat)]
                if pos:
                    k = seen.get(key, 0); seen[key] = k + 1
                    ln = lmap[pos[min(k, len(pos) - 1)]]
                    if cur is None or ln != cur["line"]:
                        rec = {"line": ln, "key": key, "incl": cost, "excl": cost, "text": " ".join(" ".join(tl).split())[:70], "cats": {}}
                        if cur is not None: cur["excl"] -= cost
                        else: total += cost
                        tacs.append(rec)
        stack.append([ind, rec, cost, 0, cat])
    while stack: close(stack.pop())
    top = sorted(tacs, key=lambda r: -r["excl"])[:TOPN]
    return total / 1000, top, bool(entries)

def _kind(cat):
    """Group Lean profiler categories into the kinds of work an author can act on."""
    if "synthInstance" in cat: return "instance search"
    if "isDefEq" in cat or "unify" in cat.lower(): return "unification"
    if "simp" in cat.lower(): return "simp"
    if "whnf" in cat or "reduce" in cat.lower(): return "reduction"
    if cat.startswith("Elab") or cat.startswith("Meta"): return "elaboration"
    return cat

class LSP:
    def __init__(self):
        self.p = subprocess.Popen(["lake", "env", "lean", "--server"], cwd=WS, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    def send(self, o):
        b = json.dumps(o).encode()
        self.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(b) + b); self.p.stdin.flush()
    def recv(self):
        n = 0
        while True:
            l = self.p.stdout.readline()
            if not l: return None
            if l.lower().startswith(b"content-length"): n = int(l.split(b":")[1])
            if l in (b"\r\n", b"\n"): break
        return json.loads(self.p.stdout.read(n))

def lsp_run(path, text, goal_lines):
    c = LSP(); uri = "file://" + path
    try:
        c.send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"processId": None, "rootUri": "file://" + WS, "capabilities": {}}})
        while (m := c.recv()) and m.get("id") != 1: pass
        c.send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        c.send({"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {"textDocument": {"uri": uri, "languageId": "lean4", "version": 1, "text": text}}})
        diags = []
        while (m := c.recv()):
            if m.get("method") == "textDocument/publishDiagnostics": diags = m["params"]["diagnostics"]
            if m.get("method") == "$/lean/fileProgress" and not m["params"]["processing"]: break
        lines = text.split("\n"); goals = {}; i = 10
        for ln in goal_lines:
            i += 1
            c.send({"jsonrpc": "2.0", "id": i, "method": "$/lean/plainGoal", "params": {"textDocument": {"uri": uri}, "position": {"line": ln - 1, "character": len(lines[ln - 1])}}})
            while (m := c.recv()) and m.get("id") != i: pass
            r = (m or {}).get("result") or {}
            goals[ln] = len(r.get("goals", [])) if r else None
        return diags, goals
    finally:
        c.p.kill()

def main():
    if len(sys.argv) not in (3, 4):
        print(__doc__); sys.exit(2)
    rd = os.path.abspath(sys.argv[1]); cand = os.path.abspath(sys.argv[2])
    row = open(os.path.join(rd, "row.txt")).read().strip()
    lane = (sys.argv[3] if len(sys.argv) == 4 else (re.match(r"cand-([DR])-", os.path.basename(cand)) or [0, "X"])[1]).upper()
    if row not in HEADS: print("unknown row"); sys.exit(2)
    head = open(os.path.join(HERE, "heads", HEADS[row][0])).read()
    if not head.endswith("\n"): head += "\n"
    ctext = open(cand).read()
    if not ctext.endswith("\n"): ctext += "\n"
    global WS; WS = HEADS[row][1]
    off = head.count("\n"); clines = ctext.split("\n")
    os.makedirs("/tmp/claude-1000", exist_ok=True)
    t0 = time.time()
    with open(f"/tmp/claude-1000/lean-diag-{hashlib.md5(row.encode()).hexdigest()[:8]}-{lane}.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        wait_mem()
        d = tempfile.mkdtemp(prefix="diag-", dir="/tmp/claude-1000")
        p_prof = os.path.join(d, "prof.lean"); p_plain = os.path.join(d, "plain.lean")
        opts = "set_option trace.profiler true in\nset_option trace.profiler.useHeartbeats true in\nset_option trace.profiler.threshold 1 in\n"
        assert "-- DIAG_OPTS\n" in head, "head file lacks the -- DIAG_OPTS marker"
        open(p_prof, "w").write(head.replace("-- DIAG_OPTS\n", opts, 1) + ctext)
        open(p_plain, "w").write(head + ctext)
        poff_prof = off + 3
        # profile compile: line numbers inside prof file are shifted by 3 option lines; we match by text so use cand lines
        total, top, ok = profile(p_prof, poff_prof, clines, ctext)
        # goals: proof lines = after the first line containing ':=' (statement may span lines)
        start = next((i for i, l in enumerate(clines, 1) if ":=" in l), 1)
        glines = [i for i in range(start + 1, len(clines) + 1) if clines[i - 1].strip() and not clines[i - 1].lstrip().startswith("--")]
        diags, goals = lsp_run(p_plain, head + ctext, [off + i for i in glines])
        for f in (p_prof, p_plain): os.remove(f)
        os.rmdir(d)
    # ---- output
    print(f"== diag {os.path.basename(cand)} ({time.time()-t0:.0f}s) ==")
    print("NOTE: profile heartbeats are inflated ~29% by the tracing; they only rank steps. The official count comes ONLY from try.py.")
    print(f"\n(i) Costliest tactic steps (exclusive heartbeats, profile units; total tactic block ~{total:.0f}):")
    if not top: print("  (no profile data parsed)")
    for n_, r in enumerate(top):
        print(f"  L{r['line']:<3} {r['excl']/1000:7.0f} hb (incl {r['incl']/1000:.0f})  {r['text']}")
        cats = sorted(((k, v / 1000) for k, v in r["cats"].items() if v / 1000 >= 1), key=lambda kv: -kv[1])
        if n_ < 3 and cats:
            print("        where it goes: " + ", ".join(f"{k} {v:.0f}" for k, v in cats[:5]))
    print("\n(ii) Goal count after each proof line (^ = rise of 2 or more, v = drop of 2 or more):")
    seq = [(i, goals.get(off + i)) for i in glines]
    runs = []
    for i, g in seq:
        if runs and runs[-1][2] == g: runs[-1][1] = i
        else: runs.append([i, i, g])
    prev = None; parts = []
    for a, b2, g in runs:
        mark = ""
        if g is not None and prev is not None:
            mark = "^" if g - prev >= 2 else ("v" if prev - g >= 2 else "")
        parts.append((f"{a}" if a == b2 else f"{a}-{b2}") + f":{'?' if g is None else g}{mark}")
        if g is not None: prev = g
    print("  " + " ".join(parts))
    print("\n(iii) Compiler messages (warnings, info, errors) with candidate line numbers:")
    shown = set(); n = 0
    for x in sorted(diags, key=lambda x: (x["range"]["start"]["line"], x["severity"])):
        ln = x["range"]["start"]["line"] + 1 - off
        sev = {1: "error", 2: "warning", 3: "info", 4: "hint"}.get(x["severity"], "?")
        msg = " ".join(x["message"].split())[:500]
        if ln < 1: continue  # messages from the file prefix, not the candidate
        if (ln, msg) in shown or msg.startswith("unclosed sections or namespaces"): continue  # an artefact of cutting the file at the theorem
        shown.add((ln, msg)); n += 1
        print(f"  L{ln if ln >= 1 else 'head'} [{sev}] {msg}")
    if not n: print("  (none: no linter warnings, no suggestions)")
    # progress log
    try:
        sys.path.insert(0, HERE)
        rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "epoch": int(time.time()), "lane": lane, "kind": "diag",
               "details": {"cand": os.path.basename(cand), "secs": round(time.time() - t0, 1), "messages": n,
                           "top": [[r["line"], round(r["excl"] / 1000)] for r in top[:3]]}}
        with open(os.path.join(rd, ".progress.lock"), "a") as lk2:
            fcntl.flock(lk2, fcntl.LOCK_EX)
            with open(os.path.join(rd, "progress.jsonl"), "a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as e:
        print("(progress log failed: %s)" % e)

main()
