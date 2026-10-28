"""Launch stock Codex CLI (gpt-6.1-sol + gpt-6-luna subagents + lean-lsp-mcp) in a bwrap sandbox on one benchmark theorem.

    uv run python experiments/codex-oob/launch.py run --theorem NAME --run-id ID [--dry]

See LAUNCH.md. The watcher enforces the cost / wall-clock stops; the agent never sees them.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

RUNS = REPO / "runs" / "codex-oob"
TOOLS = RUNS / "_tools"  # shared lean-lsp-mcp install (venv shebangs need the same absolute path in the sandbox)
LOCAL_BASE = Path("/tmp/claude-1000/codex-oob")  # overlay upper/work dirs: must be a local fs, not ntfs3
LSP_VERSION = "0.31.0"
CODEX_PKG = Path(os.path.realpath(shutil.which("codex") or "/home/linuxbrew/.linuxbrew/bin/codex")).parent.parent
UV_PYTHON = Path.home() / ".local/share/uv/python"
ELAN = Path(os.path.realpath(Path.home() / ".elan"))
BENCHMARK_MODEL = "gpt-6.1-sol"
LUNA_MODEL = "gpt-6-luna"
# USD per 1M tokens: input (non-cached), cached input, output (includes reasoning)
PRICES = {"sol": (2.0, 0.1, 10.0), "luna": (0.1, 0.01, 0.5)}
SBX_PATH = f"/opt/bin:/opt/elan/bin:{CODEX_PKG}/bin:{CODEX_PKG}/codex-path:{TOOLS}/bin:/usr/local/bin:/usr/bin:/bin"
USAGE_MARKERS = ("usage limit", "usage_limit_reached", "hit your usage")
# The one fixed message a human Codex user would type when the agent stops early (--resumes).
RESUME_MESSAGE = "Keep improving the proof."


def best_logged(run: Path) -> str | None:
    """Proof of the highest-scoring passing entry in the score log (full proxy, or the projected one for fast checks)."""
    best, best_score = None, None
    try:
        for line in (run / "score-log.jsonl").open(encoding="utf-8"):
            e = json.loads(line)
            r = e["reply"]
            value = r.get("local_proxy") if r.get("mode") == "full" else r.get("proxy_if_all_pass")
            if r.get("ok") and value is not None and all(v["passed"] for v in r["versions"].values()):
                if best_score is None or value > best_score:
                    best, best_score = e["proof"], value
    except (OSError, ValueError, KeyError):
        pass
    return best


def main_thread_id(run: Path) -> str | None:
    """The first thread.started in the event stream is the main agent; subagents get their own sessions."""
    try:
        for line in (run / "codex-events.jsonl").open(encoding="utf-8", errors="replace"):
            if '"thread.started"' in line:
                return json.loads(line).get("thread_id")
    except (OSError, ValueError):
        pass
    return None


def log(msg: str) -> None:
    print(f"[launch {time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------------------------------------------- score server

def start_score_server(run: Path, args) -> subprocess.Popen:
    cmd = ["uv", "run", "python", str(HERE / "oob_score.py"), "serve", "--theorem", args.theorem, "--run-dir", str(run)]
    if args.primary_only:
        cmd += ["--primary-only"]
    proc = subprocess.Popen(cmd, cwd=REPO, stdout=open(run / "score-server.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
    (run / "score-server.pid").write_text(str(proc.pid))
    log(f"score server pid {proc.pid}; waiting for prepared.json + socket")
    deadline = time.time() + 1800
    while time.time() < deadline:
        if proc.poll() is not None:
            raise SystemExit(f"score server exited early ({proc.returncode}); see {run}/score-server.log")
        if (run / "prepared.json").exists() and (run / "score.sock").exists():
            return proc
        time.sleep(1)
    raise SystemExit("score server did not become ready in 30 min")


def score_request(run: Path, text: str, mode: str = "full", timeout: float = 3600) -> dict:
    dfd = os.open(run, os.O_RDONLY)
    try:
        with socket.socket(socket.AF_UNIX) as conn:
            conn.settimeout(timeout)
            conn.connect(f"/proc/self/fd/{dfd}/score.sock")
            conn.sendall((json.dumps({"file_text": text, "mode": mode}) + "\n").encode())
            data = b""
            while not data.endswith(b"\n"):
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
        return json.loads(data)
    finally:
        os.close(dfd)


def kill_pid(pid: int, grace: float = 20) -> None:
    """SIGTERM the process group (children are started in their own session), wait, then SIGKILL."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        end = time.time() + (grace if sig == signal.SIGTERM else 3)
        while time.time() < end:
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.5)


# ---------------------------------------------------------------- codex home

def lean_tool_bin() -> Path:
    exe = TOOLS / "bin" / "lean-lsp-mcp"
    if not exe.exists():
        TOOLS.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "UV_TOOL_DIR": str(TOOLS / "venvs"), "UV_TOOL_BIN_DIR": str(TOOLS / "bin")}
        log(f"installing lean-lsp-mcp=={LSP_VERSION} into {TOOLS}")
        subprocess.run(["uv", "tool", "install", f"lean-lsp-mcp=={LSP_VERSION}"], env=env, check=True)
    return exe


def write_codex_home(run: Path, args, lsp_bin: Path) -> None:
    home = run / "codex-home"
    (home / "agents").mkdir(parents=True)
    shutil.copy(Path.home() / ".codex" / "auth.json", home / "auth.json")
    os.chmod(home / "auth.json", 0o600)
    sandbox_mode = args.codex_sandbox
    config = f'''model = "{BENCHMARK_MODEL}"
model_reasoning_effort = "{args.effort}"
approval_policy = "never"
sandbox_mode = "{sandbox_mode}"
web_search = "disabled"

[features]
multi_agent = true

[agents.luna]
description = "Smaller, cheaper worker model for delegated subtasks."
config_file = "/codex-home/agents/luna.toml"

[projects."/work/project"]
trust_level = "trusted"

[mcp_servers.lean]
command = "{lsp_bin}"
args = ["--lean-project-path", "/work/project"]
startup_timeout_sec = 90
tool_timeout_sec = 300

[mcp_servers.lean.env]
LEAN_PROJECT_PATH = "/work/project"
PATH = "{SBX_PATH}"
HOME = "/home/u"
ELAN_HOME = "/opt/elan"
'''
    (home / "config.toml").write_text(config)
    (home / "agents" / "luna.toml").write_text(f'model = "{LUNA_MODEL}"\n')


# ---------------------------------------------------------------- sandbox

def fake_gitdirs(run: Path, workspace: Path, upper: Path) -> None:
    """Packages that are git worktrees point `.git` at host paths. Give lake a fake gitdir (HEAD + origin url) so its
    manifest check passes without exposing the host repos."""
    manifest = json.loads((workspace / "lake-manifest.json").read_text())
    pkgs_dir = manifest.get("packagesDir", ".lake/packages")
    for pkg in manifest["packages"]:
        gitfile = workspace / pkgs_dir / pkg["name"] / ".git"
        if not gitfile.is_file():
            continue
        gd = run / "gitfake" / pkg["name"]
        (gd / "refs").mkdir(parents=True)
        (gd / "objects").mkdir()
        (gd / "HEAD").write_text(pkg["rev"] + "\n")
        (gd / "config").write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = {pkg["url"]}\n')
        target = upper / pkgs_dir / pkg["name"]
        target.mkdir(parents=True, exist_ok=True)
        (target / ".git").write_text(f"gitdir: /opt/gitfake/{pkg['name']}\n")


def bwrap_cmd(run: Path, prepared: dict, upper: Path, work: Path) -> list[str]:
    rel = prepared["rel_path"]
    b = ["bwrap", "--die-with-parent", "--unshare-pid", "--new-session", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
         "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
         "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/sbin", "/sbin"]
    for etc in ("resolv.conf", "hosts", "passwd", "group", "nsswitch.conf", "ssl", "ca-certificates", "localtime", "ld.so.cache", "alternatives"):
        if Path("/etc", etc).exists():
            b += ["--ro-bind", f"/etc/{etc}", f"/etc/{etc}"]
    b += ["--ro-bind", str(ELAN), "/opt/elan",
          "--ro-bind", str(CODEX_PKG), str(CODEX_PKG),
          "--ro-bind", str(UV_PYTHON), str(UV_PYTHON),
          "--ro-bind", str(TOOLS), str(TOOLS),
          "--ro-bind", str(run / "gitfake"), "/opt/gitfake",
          "--ro-bind", str(HERE / "score"), "/opt/bin/score",
          "--overlay-src", prepared["workspace"], "--overlay", str(upper), str(work), "/work/project",
          "--bind", str(run / "scratch"), "/work/scratch",
          "--bind", str(run / "codex-home"), "/codex-home",
          "--bind", str(run / "home"), "/home/u",
          "--bind", str(run / "score.sock"), "/run/score/score.sock",
          "--chdir", "/work/project"]
    env = {"HOME": "/home/u", "CODEX_HOME": "/codex-home", "ELAN_HOME": "/opt/elan", "PATH": SBX_PATH,
           "SCORE_SOCK": "/run/score/score.sock", "SCORE_TARGET": f"/work/project/{rel}", "LEAN_PROJECT_PATH": "/work/project",
           "UV_CACHE_DIR": "/home/u/.cache/uv", "TERM": "dumb", "LANG": "C.UTF-8", "TMPDIR": "/tmp"}
    b += ["--clearenv"]
    for k, v in env.items():
        b += ["--setenv", k, v]
    return b


# ---------------------------------------------------------------- cost

def session_cost(path: Path) -> tuple[str, dict | None, float]:
    model, usage = "", None
    try:
        for line in path.open(encoding="utf-8", errors="replace"):
            if '"token_count"' not in line and '"turn_context"' not in line and '"session_meta"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            p = d.get("payload") or {}
            if d.get("type") in ("turn_context", "session_meta") and p.get("model"):
                model = p["model"]
            if p.get("type") == "token_count" and p.get("info"):
                usage = p["info"].get("total_token_usage") or usage
    except OSError:
        pass
    if not usage:
        return model, None, 0.0
    price = PRICES["luna" if "luna" in model else "sol"]
    inp, cached, out = usage.get("input_tokens", 0), usage.get("cached_input_tokens", 0), usage.get("output_tokens", 0)
    usd = ((inp - cached) * price[0] + cached * price[1] + out * price[2]) / 1e6
    return model, usage, usd


def cost_snapshot(run: Path) -> dict:
    per_session, per_model, total = {}, {}, 0.0
    for f in sorted((run / "codex-home" / "sessions").rglob("*.jsonl")):
        model, usage, usd = session_cost(f)
        per_session[f.name] = {"model": model, "usd": round(usd, 6), "usage": usage}
        per_model[model or "unknown"] = round(per_model.get(model or "unknown", 0) + usd, 6)
        total += usd
    snap = {"total_usd": round(total, 6), "per_model": per_model, "per_session": per_session, "time": time.time()}
    (run / "cost.json").write_text(json.dumps(snap, indent=1))
    return snap


def usage_limit_seen(run: Path, offsets: dict) -> bool:
    for name in ("codex-events.jsonl", "codex-stderr.log"):
        p = run / name
        if not p.exists():
            continue
        with p.open("rb") as h:
            h.seek(offsets.get(name, 0))
            chunk = h.read().decode("utf-8", "replace").lower()
            offsets[name] = h.tell()
        if any(m in chunk for m in USAGE_MARKERS):
            return True
    return False


# ---------------------------------------------------------------- prompt

def version_names(versions) -> str:
    names = []
    for v in versions:
        if isinstance(v, dict):
            names += list(v)
        elif isinstance(v, (list, tuple)):
            names.append(str(v[0]))
        else:
            names.append(str(v))
    return ", ".join(names)


# Codex 0.163 tells the model not to spawn sub-agents unless the user explicitly asks, so --delegate asks.
DELEGATE_NOTE = ("- Use subagents: delegate work to gpt-6-luna subagents, several in parallel on different ideas or parts "
                 "of the proof, and check their results yourself.\n"
                 "- Use the Lean language-server tools (goals, diagnostics, profiling) alongside `score`.\n")
PACKET_NOTE = ("- /work/scratch/packet.md has background on this theorem: the scoring rules, the original proof's "
               "per-step costs, goal states and project definitions.\n")


SCORE_FULL = ("- `score [FILE]` is a read-only command that reports proof tokens, heartbeats and the compile result for "
              "your file. `score --full` checks every listed Lean version and gives the official proxy score.")
SCORE_PRIMARY = ("- `score [FILE]` is a read-only command that compiles your file on this sandbox's Lean version and reports "
                 "proof tokens, heartbeats and the proxy score the proof gets if it passes every version.")
# A past run spent its late budget on whole-package builds and polling their logs.
VERIFY_NOTE = ("- `score` is the verifier: a passing `score` is all the checking a proof needs. Do not build the package "
               "or other modules; spend the time on new attempts at a shorter or cheaper proof.\n")


def codex_packet(theorem: str) -> str:
    """Our harness's kickoff packet without its team/tool section, which names harness tools Codex does not have."""
    from arena.campaign import packet

    text = packet(theorem, BENCHMARK_MODEL)
    start, end = text.find("\nTeam\n"), text.find("\nGoals before original steps")
    if start != -1 and end > start:
        text = text[:start] + text[end:]
    return "\n".join(line for line in text.splitlines() if "read(node=" not in line) + "\n"


def write_prompt(run: Path, prepared: dict, args) -> None:
    rel = prepared["rel_path"]
    extra = ""
    if args.delegate:
        extra += DELEGATE_NOTE
    if args.packet:
        (run / "scratch" / "packet.md").write_text(codex_packet(args.theorem))
        extra += PACKET_NOTE
    versions = version_names(prepared["versions"])
    if args.primary_only:
        goal_versions = (f"on this sandbox's Lean version ({versions.split(', ')[0]}); after your session it is also "
                         f"checked on the other benchmark versions")
        score_tool = SCORE_PRIMARY
        extra += VERIFY_NOTE
    else:
        goal_versions = f"on every one of these Lean versions: {versions}"
        score_tool = SCORE_FULL
    tpl = (HERE / "prompts" / "task.md").read_text()
    text = tpl.format(theorem=args.theorem, file=f"/work/project/{rel}", statement=prepared["statement"],
                      goal_versions=goal_versions, score_tool=score_tool, extra_notes=extra)
    (run / "prompt.md").write_text(text)


# ---------------------------------------------------------------- dry battery

def sandbox_sh(base: list[str], script: str, timeout: int = 900) -> tuple[int, str, float]:
    t = time.time()
    try:
        p = subprocess.run(base + ["sh", "-c", script], capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip(), time.time() - t
    except subprocess.TimeoutExpired:
        return 124, "timeout", time.time() - t


MCP_INIT = r'''
import json, subprocess, sys, os
p = subprocess.Popen(["lean-lsp-mcp", "--lean-project-path", "/work/project"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
req = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "dry", "version": "0"}}}
p.stdin.write(json.dumps(req) + "\n"); p.stdin.flush()
line = p.stdout.readline()
p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n"); p.stdin.flush()
tools = json.loads(p.stdout.readline())["result"]["tools"]
p.kill()
print("initialize ok" if '"result"' in line else "BAD " + line, len(tools), "tools")
sys.exit(0 if '"result"' in line and tools else 1)
'''


def dry_checks(run: Path, prepared: dict, base: list[str], upper: Path, args) -> None:
    rel = prepared["rel_path"]
    f = f"/work/project/{rel}"
    results = []

    def rec(name, ok, detail=""):
        results.append((name, ok, detail))
        log(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")

    rc, out, _ = sandbox_sh(base, f"ls {REPO} {REPO}/runs {REPO}/runs/codex-oob; test ! -e {REPO}/arena")
    rec("repo/runs not visible (only runs/codex-oob/_tools)", out.split() == [f"{REPO}:", "runs", f"{REPO}/runs:", "codex-oob", f"{REPO}/runs/codex-oob:", "_tools"], out.replace("\n", " ")[:160])
    real_codex = os.path.realpath(Path.home() / ".codex")
    rc, out, _ = sandbox_sh(base, f"test ! -e {Path.home()}/.codex/auth.json && test ! -e {real_codex}/auth.json && test ! -e {Path.home()}/.claude && test ! -e {Path.home()}/.pi; echo ok")
    rec("real ~/.codex/auth.json, ~/.claude, ~/.pi not visible", rc == 0)
    rc, out, _ = sandbox_sh(base, f"test -s {f} && head -c 80 {f} | head -1")
    rec("read theorem file", rc == 0, out[:80])
    rc, out, _ = sandbox_sh(base, f"cp {f} /tmp/x && cat /tmp/x > {f} && echo wrote")
    rec("write theorem file", rc == 0 and "wrote" in out, out[:80])
    rc, out, dt = sandbox_sh(base, f"lake env lean {f} > /tmp/lean.out 2>&1; rc=$?; head -c 600 /tmp/lean.out; exit $rc", 1800)
    out_clean = "\n".join(line for line in out.splitlines() if "has local changes" not in line)
    rec("lake env lean compiles file", rc == 0 and "error" not in out_clean.lower(), f"{dt:.1f}s {out_clean[:150]!r}")
    rc, out, dt = sandbox_sh(base, "score --json", 3600)
    ok = '"ok": true' in out
    rec("score returns ok", rc == 0 and ok, f"{dt:.1f}s {'' if ok else out[:200]}")
    (run / "scratch" / "mcp_init.py").write_text(MCP_INIT)
    rc, out, dt = sandbox_sh(base, "python3 /work/scratch/mcp_init.py", 300)
    rec("lean-lsp-mcp initialize", rc == 0, f"{dt:.1f}s {out[-150:]}")
    rc, out, _ = sandbox_sh(base, "codex --version")
    rec("codex --version", rc == 0, out)
    rc, out, _ = sandbox_sh(base, "codex sandbox echo nested-ok 2>&1 | tail -3")
    rec("codex nested linux sandbox (info)", "nested-ok" in out, out.replace("\n", " ")[:200])

    if args.no_model:
        log("skipping the model call (--no-model)")
        _finish(run, results)
        return
    # the one allowed model call
    log("tiny model call (gpt-6-luna)")
    call = base + ["codex", "exec", "--json", "--skip-git-repo-check", "-C", "/work/project", "-m", LUNA_MODEL, "Reply with the word OK."]
    ev = run / "codex-events.jsonl"
    with ev.open("w") as so, (run / "codex-stderr.log").open("w") as se:
        try:
            p = subprocess.run(call, stdin=subprocess.DEVNULL, stdout=so, stderr=se, timeout=300)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = 124
    events = ev.read_text()
    stderr = (run / "codex-stderr.log").read_text()
    reply_ok = '"OK' in events or "\\\"OK" in events or "OK" in events
    snap = cost_snapshot(run)
    rec("luna call: exit 0 and reply OK", rc == 0 and reply_ok, f"rc={rc}")
    rc, out, _ = sandbox_sh(base, "codex mcp list 2>&1 | grep -E '^lean ' | grep -c enabled")
    rec("codex sees lean MCP server (enabled)", rc == 0, "exec --json does not log MCP startup")
    rc, out, _ = sandbox_sh(base, "codex debug prompt-input 2>&1 | grep -c spawn_agent")
    rec("multi_agent tools present (spawn_agent)", rc == 0, "")
    rec("watcher cost parse > 0", snap["total_usd"] > 0, f"${snap['total_usd']:.6f} {snap['per_model']}")
    _finish(run, results)


def _finish(run: Path, results: list) -> None:
    (run / "dry-results.json").write_text(json.dumps([{"name": n, "pass": ok, "detail": d} for n, ok, d in results], indent=1))
    print("\n=== dry summary ===")
    for n, ok, d in results:
        print(f"{'PASS' if ok else 'FAIL'}  {n}")


# ---------------------------------------------------------------- main run

def run_cmd(args) -> None:
    run = RUNS / args.run_id
    if run.exists():
        raise SystemExit(f"{run} exists; refusing")
    run.mkdir(parents=True)
    for d in ("scratch", "home"):
        (run / d).mkdir()
    upper_base = LOCAL_BASE / args.run_id
    upper, work = upper_base / "upper", upper_base / "work"
    upper.mkdir(parents=True)
    work.mkdir()
    (run / "overlay-path.txt").write_text(str(upper_base) + "\n")
    t0 = time.time()
    server = start_score_server(run, args)
    state = {"codex": None}
    try:
        prepared = json.loads((run / "prepared.json").read_text())
        rel = prepared["rel_path"]
        ws = Path(prepared["workspace"])
        fake_gitdirs(run, ws, upper)
        target = upper / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(prepared["text"])
        lsp = lean_tool_bin()
        write_codex_home(run, args, lsp)
        write_prompt(run, prepared, args)
        base = bwrap_cmd(run, prepared, upper, work)
        (run / "bwrap-cmd.txt").write_text(shlex.join(base) + "\n")
        if args.dry:
            dry_checks(run, prepared, base, upper, args)
            return
        offsets, resumes = {}, 0
        cmd = base + ["codex", "exec", "--json", "--skip-git-repo-check", "-C", "/work/project", "-"]
        stdin = (run / "prompt.md").open("rb")
        while True:
            proc = subprocess.Popen(cmd, stdin=stdin, stdout=(run / "codex-events.jsonl").open("ab"),
                                    stderr=(run / "codex-stderr.log").open("ab"), start_new_session=True)
            state["codex"] = proc
            (run / "codex.pid").write_text(str(proc.pid))
            log(f"codex started pid {proc.pid} (resume {resumes})")
            reason = None
            while reason is None:
                time.sleep(10)
                snap = cost_snapshot(run)
                elapsed = time.time() - t0
                if proc.poll() is not None:
                    reason = f"codex_exit_{proc.returncode}"
                elif snap["total_usd"] >= args.limit_usd:
                    reason = "cost_limit"
                elif elapsed >= args.wall_min * 60:
                    reason = "wall_clock"
                elif usage_limit_seen(run, offsets):
                    reason = "usage_limit_error"
                if int(elapsed) % 60 < 10:
                    log(f"elapsed {elapsed/60:.1f} min, cost ${snap['total_usd']:.3f}")
            if proc.poll() is None:
                kill_pid(proc.pid)
            # Codex exits 1 on a usage-limit error, often before the next poll reads it (oob-sol-ski-1c).
            if reason.startswith("codex_exit_") and usage_limit_seen(run, offsets):
                reason = "usage_limit_error"
            thread = main_thread_id(run)
            if reason != "codex_exit_0" or resumes >= args.resumes or not thread:
                break
            resumes += 1
            log(f"codex ended on its own; resume {resumes}/{args.resumes} of thread {thread}")
            cmd = base + ["codex", "exec", "resume", "--json", "--skip-git-repo-check", thread, RESUME_MESSAGE]
            stdin = subprocess.DEVNULL
        snap = cost_snapshot(run)
        elapsed = time.time() - t0
        (run / "stop.json").write_text(json.dumps({"reason": reason, "resumes": resumes, "elapsed_s": round(elapsed, 1), "total_usd": snap["total_usd"]}, indent=1))
        log(f"stopped: {reason}")
        final_text = (upper / rel).read_text() if (upper / rel).exists() else prepared["text"]
        (run / "final.lean").write_text(final_text)
        # Full checks run in-process: with --primary-only the server refuses them from the socket.
        from oob_score import score as full_score

        final = full_score(prepared, {"file_text": final_text, "mode": "full"})
        (run / "final-score.json").write_text(json.dumps(final, indent=1))
        best_log = best_logged(run)
        if best_log:
            best = full_score(prepared, {"file_text": prepared["prefix"] + best_log, "mode": "full"})
            (run / "best.lean").write_text(prepared["prefix"] + best_log)
            (run / "best-score.json").write_text(json.dumps(best, indent=1))
            print("best logged proof, full check:", json.dumps({k: best.get(k) for k in ("ok", "tokens", "heartbeats", "local_proxy")}))
        print("\n=== summary ===")
        print(f"reason {reason}; elapsed {elapsed/60:.1f} min; cost ${snap['total_usd']:.3f} {snap['per_model']}")
        print("final score:", json.dumps({k: final.get(k) for k in ("ok", "tokens", "reference_tokens", "heartbeats", "local_proxy", "error")}))
    except KeyboardInterrupt:
        if state["codex"] and state["codex"].poll() is None:
            kill_pid(state["codex"].pid)
        raise
    finally:
        if server.poll() is None:
            kill_pid(server.pid, grace=5)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--theorem", required=True)
    r.add_argument("--run-id", required=True)
    r.add_argument("--limit-usd", type=float, default=2.5)
    r.add_argument("--wall-min", type=float, default=120)
    r.add_argument("--effort", default="high")
    r.add_argument("--codex-sandbox", default="danger-full-access", choices=["danger-full-access", "workspace-write", "read-only"])
    r.add_argument("--resumes", type=int, default=0, help="resume the main thread this many times when codex ends on its own")
    r.add_argument("--delegate", action="store_true", help="prompt explicitly asks for luna subagents and the Lean tools")
    r.add_argument("--packet", action="store_true", help="write our packet (minus its team/tool section) to /work/scratch/packet.md")
    r.add_argument("--primary-only", action="store_true", help="agent checks the primary version only; the launcher does the full check")
    r.add_argument("--dry", action="store_true")
    r.add_argument("--no-model", action="store_true", help="with --dry: skip the tiny gpt-6-luna call")
    run_cmd(ap.parse_args())


if __name__ == "__main__":
    main()
