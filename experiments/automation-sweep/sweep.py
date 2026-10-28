"""Offline automation sweep: try Lean automation and deterministic rewrites on every compiled proof of a row.

Research only. No model calls; Lean on the row's primary toolchain is the only judge.

  uv run python experiments/automation-sweep/sweep.py --rows Core.InitsUpdatesComm --minutes 10 --out runs/analysis/automation-sweep/pilot

Inputs: the run behind each row of a submission (its ledger's compiled candidates) plus the submitted proof.
Outputs in --out: results.jsonl (one line per check, resumable), winners.jsonl, REPORT.md.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import glob
import importlib
import hashlib
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from arena import engine, index, scoring  # noqa: E402
run_cli = importlib.import_module("arena.cli.run")  # the package re-exports a `run` function
from arena.golf import body_start, candidates  # noqa: E402
from arena.steps import split_steps  # noqa: E402

SUBMISSION = ROOT / "runs/pi-budget/v9-submission-b"

# Closers tried at every position. `?` tactics print suggestions; those are compiled as their own variants.
CLOSERS = [
    "grind", "simp_all", "simp [*]", "aesop", "omega", "decide", "tauto", "trivial", "rfl", "assumption",
    "contradiction", "nofun", "solve_by_elim", "simp +arith", "decide +kernel", "infer_instance",
    "exact_mod_cast ‹_›", "cases_type* And Or Exists <;> grind",
]
SUGGESTERS = ["try?", "grind?", "exact?", "aesop?", "simp_all?", "simp?", "hint", "rw?"]
HINTED = ["grind [{h}]", "simp_all [{h}]", "solve_by_elim [{h}]", "grind? [{h}]", "simp [{h}, *]"]
MATHLIB = ["fun_prop", "positivity", "linarith", "nlinarith", "ring", "ring_nf", "field_simp", "module", "abel",
           "norm_num", "continuity", "order", "bound", "cc"]
SPLITTERS = ("induction ", "cases ", "rcases ", "obtain ", "match ", "fun_induction ")
COLLAPSE = ["{s} <;> grind", "{s} <;> grind [{h}]", "{s} <;> simp_all", "{s} <;> simp_all [{h}]", "{s} <;> aesop"]

_IDENT = re.compile(r"(?<![\w.'])[A-Za-z_][\w'.₀-₉]*")
_TRY_THIS = re.compile(r"Try this:\s*(?:\[apply\]\s*)?(.+)")
_LOCK = threading.Lock()
_STOP = set("""intro intros have show from fun by exact apply refine cases rcases obtain induction simp simp_all simpa rw
rwa use at with only using generalizing constructor assumption this let match case all_goals any_goals first try grind
omega decide aesop subst calc conv left right symm trivial rfl exfalso specialize unfold change suffices nofun nomatch
exists refine' split by_cases contradiction choose expose_names cases_type next""".split())


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def tokens(proof: str, statement: str) -> int | None:
    try:
        return engine._proof_length(proof, statement)
    except ValueError:  # the pinned counter cannot parse this text
        return None


# ── inputs ──────────────────────────────────────────────────────────────────


def _run_dir(source: str) -> Path | None:
    run_id = source.split(" (")[0]
    hits = [Path(p) for p in glob.glob(str(ROOT / "runs/**" / run_id), recursive=True) if Path(p).is_dir()]
    return next((h for h in hits if (h / "ledger.jsonl").exists()), None)


def compiled_proofs(name: str) -> list[str]:
    """Every primary-compiled candidate of the run behind this row, plus the submitted proof."""
    source = json.loads((SUBMISSION / "scores.json").read_text())[name]["source"]
    proofs: list[str] = []
    for line in (SUBMISSION / "submission.jsonl").read_text().splitlines():
        if json.loads(line)["name"] == name:
            proofs.append(json.loads(line)["proof"])
    if source.endswith(".lean"):
        proofs += [Path(f).read_text() for f in glob.glob(str(ROOT / Path(source).parent / "*.lean"))]
    elif (directory := _run_dir(source)) is not None:
        ok = set()
        for line in (directory / "ledger.jsonl").open():
            event = json.loads(line)
            if event.get("kind") == "evaluation":
                compat = event["result"].get("compat") or {}
                if compat and next(iter(compat.values())).get("passed"):
                    ok.add(event["candidate_id"])
        proofs += [(directory / "proofs" / f"{i}.lean").read_text() for i in ok if (directory / "proofs" / f"{i}.lean").exists()]
    proofs.append(engine.problem(name)["src"])  # the reference proof: shapes our runs never tried
    seen, unique = set(), []
    for proof in proofs:
        proof = re.sub(r"[ \t]+\n", "\n", proof.strip()) + "\n"
        if proof not in seen and "sorry" not in proof:
            seen.add(proof)
            unique.append(proof)
    return unique


def hint_names(name: str, row: dict, proofs: list[str]) -> list[str]:
    """Declaration names used by the reference proof and the run's proofs, most frequent first."""
    counts = collections.Counter()
    for text in [row["src"]] + proofs:
        counts.update(_IDENT.findall(text[len(row["statement"]):] if text.startswith(row["statement"]) else text))
    connection = index.open_index(name)
    known = []
    try:
        for ident, _ in counts.most_common(200):
            lemma_like = "_" in ident.strip("_") or "." in ident or any(c.isupper() for c in ident)
            if ident.startswith(".") or ident in _STOP or not lemma_like or len(ident) < 3 or len(known) >= 12:
                continue
            found = connection.execute(
                "SELECT 1 FROM declarations WHERE kind != 'def' AND (name = ? OR name LIKE ?) LIMIT 1",
                (ident, f"%.{ident}"),
            ).fetchone()
            if found:
                known.append(ident)
    finally:
        connection.close()
    return known


# ── variants ────────────────────────────────────────────────────────────────


def rewrites(proof: str) -> list[tuple[str, str]]:
    """Deterministic syntax rewrites not in golf.candidates. Each yields (rule, variant)."""
    out = []
    rules = [
        ("rwa", r"\brw (\[[^\]\n]*\])(?: at (\w+))?\n(\s*)(?:exact \w+|assumption)\b", r"rwa \1\n\3"),
        ("simpa", r"\bsimp( only)? (\[[^\]\n]*\])\n(\s*)exact (\w+)\b", r"simpa\1 \2 using \4\n\3"),
        ("assumption-anon", r"‹_›", "(by assumption)"),
        ("pipe-dollar", r"<\|", "$"),
        ("have-untyped", r"\bhave (\w+) : [^:\n]+ :=", r"have \1 :="),
        ("exact-term", r":= by\n\s*exact ", ":= "),
        ("intro-merge", r"\bintro ([\w ]+)\n(\s*)intro ", r"intro \1 "),
        ("simp-unonly", r"\bsimp only \[[^\]\n]*\]", "simp"),
        ("simp_all-unonly", r"\bsimp_all only \[[^\]\n]*\]", "simp_all"),
    ]
    for rule, pattern, replacement in rules:
        for match in re.finditer(pattern, proof):
            variant = proof[: match.start()] + match.expand(replacement) + proof[match.end():]
            out.append((rule, variant))
    return out


_CONTINUATION = ("|", ")", "⟨", "<;>", "]", "}", ",", "with", "=>", "·  ")


def positions(lines: list[str], statement: str) -> list[tuple[int, str, str, int, int]]:
    """Every tactic line at any depth: (line index, replacement prefix, tactic text, end of the enclosing block,
    end of the line's own sub-block). A bullet `· tac` is replaced as `· <closer>` and owns its whole bullet.
    Lines that cannot start a tactic only cost a failed check, so the rule stays simple."""
    indent = [len(line) - len(line.lstrip()) if line.strip() else None for line in lines]
    start = statement.count("\n") + 1
    found = []
    for i in range(start, len(lines)):
        text = lines[i].strip()
        if not text or text.startswith(_CONTINUATION) or text.endswith("=>") or text.startswith("case "):
            continue
        d = indent[i]
        bullet = text.startswith("· ")
        content = text[2:].strip() if bullet else text
        later = [j for j in range(i + 1, len(lines)) if indent[j] is not None]
        step_end = next((j for j in later if indent[j] <= d), len(lines))
        rest_end = step_end if bullet else next((j for j in later if indent[j] < d), len(lines))
        found.append((i, " " * d + ("· " if bullet else ""), content, rest_end, step_end))
    return found


def variants(row: dict, proof: str, hints: list[str], mathlib: bool) -> list[dict]:
    lines = proof.rstrip("\n").split("\n")
    h5, h10 = ", ".join(hints[:5]), ", ".join(hints[:10])
    menu = [("closer", t) for t in CLOSERS] + [("suggest", t) for t in SUGGESTERS]
    if mathlib:
        menu += [("mathlib", t) for t in MATHLIB]
    if hints:
        menu += [("hinted", t.format(h=h)) for t in HINTED for h in dict.fromkeys([h5, h10])]
    out = []
    for first, pad, head, rest_end, step_end in positions(lines, row["statement"]):
        prefix = lines[:first]
        local = list(menu)
        if head.startswith(SPLITTERS) and not head.endswith("with"):
            local += [("collapse", c.format(s=head, h=h10 or h5)) for c in COLLAPSE if hints or "{h}" not in c]
        for family, tactic in local:
            # close the rest of the enclosing block from here
            out.append({"family": family, "mode": "rest", "tactic": tactic, "line": first + 1,
                        "proof": "\n".join(prefix + [pad + tactic] + lines[rest_end:]) + "\n"})
            if family in ("closer", "hinted", "mathlib") and rest_end - first > 1:
                # the dropped lines may have served several open goals (after `constructor`, `refine`, ...)
                every = f"all_goals {tactic}"
                out.append({"family": f"{family}-all", "mode": "rest", "tactic": every, "line": first + 1,
                            "proof": "\n".join(prefix + [pad + every] + lines[rest_end:]) + "\n"})
            if step_end - first > 1 and step_end != rest_end:
                # replace only this line's own sub-block
                out.append({"family": family, "mode": "step", "tactic": tactic, "line": first + 1,
                            "proof": "\n".join(prefix + [pad + tactic] + lines[step_end:]) + "\n"})
    start = body_start(proof, row["statement"])
    for variant in candidates(proof, start):
        out.append({"family": f"golf-{variant.kind}", "mode": "rewrite", "tactic": variant.note, "line": 0,
                    "proof": variant.text if variant.text.endswith("\n") else variant.text + "\n"})
    for rule, text in rewrites(proof):
        out.append({"family": "rewrite", "mode": "rewrite", "tactic": rule, "line": 0, "proof": text})
    return out


# ── checking ────────────────────────────────────────────────────────────────


def suggestions(output: str) -> list[str]:
    """Single-line tactic suggestions from `Try this:` and the bulleted `Try these:` form."""
    found, listing, pending = [], False, False
    for raw in output.splitlines():
        if pending and raw.strip():
            found.append(re.sub(r"^\s*(?:\[apply\]\s*)?", "", raw).strip())
            pending = False
        elif "Try this:" in raw and not raw.split("Try this:", 1)[1].strip():
            pending, listing = True, False
        elif match := _TRY_THIS.search(raw):
            found.append(match.group(1).strip())
            listing = False
        elif "Try these:" in raw:
            listing = True
        elif listing and (bullet := re.match(r"\s*[•\-]\s*(?:\[apply\]\s*)?(.+)", raw)):
            found.append(bullet.group(1).strip())
        else:
            listing = False
    keep = [t for t in found if t and "?" not in t.split()[0] and "sorry" not in t]
    return list(dict.fromkeys(keep))[:8]


def check(row: dict, version: str, commit: str, item: dict) -> dict:
    started = time.monotonic()
    result = engine.compile_version(row, item["proof"], version, commit)
    output = result.get("raw_output") or ""
    sorried = "declaration uses `sorry`" in output or "declaration uses 'sorry'" in output
    return {
        "passed": bool(result.get("passed")) and not sorried,
        "sorry_fallback": sorried,
        "outcome": result.get("outcome"),
        "cause": result.get("cause"),
        "timeout": bool(result.get("timeout")) or result.get("cause") == "timeout",
        "seconds": round(time.monotonic() - started, 2),
        "suggestions": suggestions(output) if item["family"] in ("suggest", "hinted") or "?" in item["tactic"] else [],
        "error": (result.get("error_headlines") or [None])[0] if not result.get("passed") else None,
    }


def sweep_row(name: str, args, out: Path, done: set[str]) -> dict:
    row = engine.problem(name)
    version, commit = engine.versions(row)[0]
    statement = row["statement"]
    proofs = compiled_proofs(name)
    hints = hint_names(name, row, proofs)
    # Mathlib tactics apply when the project depends on Mathlib (PhysLean and Cslib import it indirectly)
    mathlib = (engine.workspace(row, version, commit) / ".lake/packages/mathlib").exists()
    submitted = tokens(proofs[0], statement)
    ref_tokens, _ = scoring.reference(name)
    print(f"[{name}] {len(proofs)} compiled proofs; submitted {submitted} tok; hints {hints}", flush=True)

    queue: dict[str, dict] = {}
    lengths = {i: tokens(p, statement) for i, p in enumerate(proofs)}
    near = set(sorted((i for i in lengths if lengths[i] is not None), key=lengths.get)[: args.near])
    reference = re.sub(r"[ \t]+\n", "\n", row["src"].strip()) + "\n"
    near |= {i for i, proof in enumerate(proofs) if proof == reference}  # suggestions also run on the reference
    for parent_index, proof in enumerate(proofs):
        parent_tokens = lengths[parent_index]
        if parent_tokens is None:
            continue
        for item in variants(row, proof, hints, mathlib):
            key = sha(item["proof"])
            if key in queue or key in done:
                continue
            t = tokens(item["proof"], statement)
            if args.families and not item["family"].startswith(tuple(args.families.split(","))):
                continue
            suggester = "?" in item["tactic"] or item["tactic"] == "hint"
            if suggester and parent_index not in near:
                continue  # suggestion tactics run only on the shortest drafts
            ceiling = min(parent_tokens, submitted + args.slack)
            if t is None or (t >= ceiling and not suggester):
                continue  # only variants shorter than both their parent and the submitted proof (+ slack)
            queue[key] = {**item, "key": key, "row": name, "parent": parent_index, "tokens": t,
                          "parent_tokens": parent_tokens}
    # families take turns, each shortest result first, so long hinted variants are not starved by short closers
    by_family: dict[str, list[dict]] = collections.defaultdict(list)
    for item in sorted(queue.values(), key=lambda v: v["tokens"]):
        by_family[item["family"]].append(item)
    lanes = [iter(items) for items in by_family.values()]
    order = []
    while lanes:
        for lane in list(lanes):
            if (item := next(lane, None)) is None:
                lanes.remove(lane)
            else:
                order.append(item)
    print(f"[{name}] {len(order)} variants queued", flush=True)

    deadline = time.monotonic() + args.minutes * 60
    stats = collections.Counter()
    results_path = out / "results.jsonl"

    def record(item: dict, outcome: dict) -> None:
        line = {k: item[k] for k in ("key", "row", "family", "mode", "tactic", "line", "parent", "tokens", "parent_tokens")}
        line.update(outcome)
        if outcome["passed"] and "?" not in item["tactic"] and item["tactic"] != "hint":
            line["proof"] = item["proof"]
        with _LOCK:
            with results_path.open("a") as handle:
                handle.write(json.dumps(line, ensure_ascii=False) + "\n")
            stats["checked"] += 1
            stats["passed"] += outcome["passed"]

    def derived(item: dict, outcome: dict) -> list[dict]:
        extra = []
        lines = item["proof"].split("\n")
        at = item["line"] - 1
        if item["mode"] == "rewrite" or not 0 <= at < len(lines) or item["tactic"] not in lines[at]:
            return extra
        for text in outcome["suggestions"]:
            proof = "\n".join(lines[:at] + [lines[at].replace(item["tactic"], text, 1)] + lines[at + 1:])
            key = sha(proof)
            if key in queue or key in done:
                continue
            count = tokens(proof, statement)
            if count is None or count >= submitted + args.slack:
                continue
            queue[key] = {**item, "family": f"from-{item['tactic'].split()[0]}", "tactic": text, "proof": proof,
                          "key": key, "tokens": count}
            extra.append(queue[key])
        return extra

    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        pending: dict = {}
        cursor = 0
        backlog: list[dict] = []
        while time.monotonic() < deadline:
            while len(pending) < args.workers:
                if backlog:
                    item = backlog.pop(0)
                elif cursor < len(order):
                    item, cursor = order[cursor], cursor + 1
                else:
                    break
                pending[pool.submit(check, row, version, commit, item)] = item
            if not pending:
                break
            finished, _ =concurrent.futures.wait(pending, timeout=5, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in finished:
                item = pending.pop(future)
                try:
                    outcome = future.result()
                except Exception as error:  # a Lean admission error must not end the sweep
                    outcome = {"passed": False, "outcome": "error", "timeout": False, "seconds": 0, "suggestions": [], "error": str(error)[:200]}
                record(item, outcome)
                backlog += derived(item, outcome)
            if stats["checked"] and stats["checked"] % 100 == 0:
                print(f"[{name}] {stats['checked']} checked, {stats['passed']} passed", flush=True)
        for future in pending:
            future.cancel()
    return {"row": name, "queued": len(queue), "submitted_tokens": submitted, "reference_tokens": ref_tokens,
            "version": version, **stats}


# ── report ──────────────────────────────────────────────────────────────────


def measure_winners(out: Path, name: str, top: int) -> None:
    """Heartbeats and primary-toolchain score for the shortest passing proofs of one row (on its warm session)."""
    items = [i for i in map(json.loads, (out / "results.jsonl").open()) if i["row"] == name and i.get("proof")]
    row = engine.problem(name)
    version, commit = engine.versions(row)[0]
    seen, winners = set(), []
    for item in sorted(items, key=lambda i: i["tokens"]):
        if item["key"] in seen or len(seen) >= top:
            continue
        seen.add(item["key"])
        result = engine.compile_version(row, item["proof"], version, commit, measure=True)
        if not result.get("passed") or result.get("heartbeats") is None:
            continue
        proxy = scoring.local_proxy(name, item["tokens"], result["heartbeats"], {version: {"passed": True}})
        winners.append({**{k: item[k] for k in ("row", "family", "tactic", "tokens", "parent_tokens")},
                        "heartbeats": result["heartbeats"], "proxy_primary": proxy, "proof": item["proof"]})
    with (out / "winners.jsonl").open("a") as handle:
        for item in winners:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")


def report(out: Path, summaries: list[dict]) -> None:
    items = [json.loads(line) for line in (out / "results.jsonl").open()]
    winners = [json.loads(line) for line in (out / "winners.jsonl").open()] if (out / "winners.jsonl").exists() else []
    scores = json.loads((SUBMISSION / "scores.json").read_text())
    lines = ["# Automation sweep report", "", "## Rows", "",
             "| Row | Checked | Passed | Submitted tok | Best tok found | Best primary proxy (submitted) |",
             "|---|---|---|---|---|---|"]
    for summary in summaries:
        name = summary["row"]
        passed = [i for i in items if i["row"] == name and i["passed"] and i.get("proof")]
        best = min((i["tokens"] for i in passed), default=None)
        row_winners = [w for w in winners if w["row"] == name]
        top = max((w["proxy_primary"] for w in row_winners), default=None)
        lines.append(f"| {name[:50]} | {summary.get('checked', 0)} | {summary.get('passed', 0)} | "
                     f"{summary['submitted_tokens']} | {best} | {top} ({scores[name]['proxy']}) |")
    lines += ["", "## Families", "", "| Family | Tried | Compiled | Timed out | Beat parent | Best cut (tok) |", "|---|---|---|---|---|---|"]
    families = collections.defaultdict(list)
    for item in items:
        families[item["family"]].append(item)
    for family, group in sorted(families.items(), key=lambda kv: -sum(i["passed"] for i in kv[1])):
        beat = [i for i in group if i["passed"] and i.get("proof") and i["tokens"] < i["parent_tokens"]]
        cut = max((i["parent_tokens"] - i["tokens"] for i in beat), default=0)
        timeouts = sum(bool(i.get("timeout")) for i in group)
        lines.append(f"| {family} | {len(group)} | {sum(i['passed'] for i in group)} | {timeouts} | {len(beat)} | {cut} |")
    slow = collections.Counter(i["tactic"].split()[0] for i in items if i.get("timeout"))
    lines += ["", "## Timeouts by tactic (rerun these with a longer limit before judging them)", ""]
    lines += [f"- `{tactic}`: {count}" for tactic, count in slow.most_common(15)] or ["- none"]
    lines += ["", "## Shortest compiled proof per row", ""]
    for summary in summaries:
        name = summary["row"]
        passed = sorted((i for i in items if i["row"] == name and i["passed"] and i.get("proof")), key=lambda i: i["tokens"])
        if passed:
            lines += [f"### {name} — {passed[0]['tokens']} tok via {passed[0]['family']}: `{passed[0]['tactic']}`",
                      "", "```lean", passed[0]["proof"].rstrip(), "```", ""]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rows", required=True, help="comma-separated benchmark names")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--minutes", type=float, default=10, help="wall-clock limit per row")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=20, help="seconds per Lean check")
    parser.add_argument("--families", default="", help="comma-separated family prefixes to keep (default all)")
    parser.add_argument("--near", type=int, default=30, help="suggestion tactics run on this many shortest drafts")
    parser.add_argument("--slack", type=int, default=0, help="also queue variants up to this many tokens over the submitted proof")
    parser.add_argument("--measure-top", type=int, default=5, help="winners per row measured for heartbeats")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    os.environ["ARENA_LEAN_TIMEOUT"] = str(args.timeout)
    done = set()
    if (args.out / "results.jsonl").exists():
        done = {json.loads(line)["key"] for line in (args.out / "results.jsonl").open()}
    summaries = []
    for name in args.rows.split(","):
        row = engine.problem(name)
        run_cli.start_lean_session(args.out, row, f"sweep-{sha(name)[:8]}")
        try:
            summaries.append(sweep_row(name, args, args.out, done))
            measure_winners(args.out, name, args.measure_top)
        finally:
            run_cli.stop_lean_session()
    (args.out / "summary.json").write_text(json.dumps(summaries, indent=1))
    report(args.out, summaries)
    print(f"report: {args.out / 'REPORT.md'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
