"""Judge a qwen_batch.py run locally: tool-call validity, timing and tokens per turn.

  uv run python experiments/open-track-modal/judge.py runs/qwen-replay/<stamp> [--payloads runs/qwen-replay/payloads.json]

Writes <stamp>/judge.md next to results.jsonl for a human to eyeball.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMOKE_ID = "smoke"
# Copy of the smoke tool in qwen_batch.py; that module imports modal, so it cannot be imported here.
SMOKE_TOOLS = [{"type": "function", "function": {
    "name": "compile", "description": "Compile a Lean proof",
    "parameters": {"type": "object", "properties": {"proof": {"type": "string"}}, "required": ["proof"]}}}]
TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}
HEAD = ["id", "ok", "tool(s)", "args_valid", "finish", "compl_tok", "secs", "reason", "content", "original"]


def _schemas(tools: list) -> dict:
    return {t["function"]["name"]: t["function"].get("parameters") or {} for t in tools if "function" in t}


def _type_ok(value, spec: dict) -> bool:
    kind = spec.get("type")
    if kind not in TYPES:
        return True
    if kind in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, TYPES[kind])


def _args_ok(raw, schema: dict) -> bool:
    try:
        args = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return False
    if not isinstance(args, dict):
        return False
    if any(key not in args for key in schema.get("required") or []):
        return False
    props = schema.get("properties") or {}
    return all(_type_ok(args[key], props[key]) for key in args if key in props)


def _verdict(result: dict, tools: list, original: list[str]) -> dict:
    response = result.get("response") or {}
    choice = (response.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    calls = message.get("tool_calls") or []
    schemas = _schemas(tools)
    names = [(call.get("function") or {}).get("name") or "" for call in calls]
    names_ok = all(name in schemas for name in names)
    args_ok = bool(calls) and all(
        name in schemas and _args_ok((call.get("function") or {}).get("arguments"), schemas[name])
        for call, name in zip(calls, names)
    )
    usage = response.get("usage") or result.get("usage") or {}
    return {
        "id": result["id"],
        "ok": result.get("status") == 200 and bool(calls) and names_ok and args_ok,
        "tools": ",".join(name if name in schemas else f"{name}?" for name in names) or "-",
        "args_ok": args_ok,
        "finish": choice.get("finish_reason") or "-",
        "compl_tok": usage.get("completion_tokens", "-"),
        "secs": result.get("seconds", 0.0),
        "reason": len(message.get("reasoning") or message.get("reasoning_content") or ""),
        "content": len(message.get("content") or ""),
        "original": ",".join(original) or "-",
        "args_text": "\n".join(f"{name}: {(call.get('function') or {}).get('arguments')}" for call, name in zip(calls, names)),
    }


def _row(verdict: dict) -> list[str]:
    return [
        verdict["id"], "yes" if verdict["ok"] else "no", verdict["tools"], "yes" if verdict["args_ok"] else "no",
        str(verdict["finish"]), str(verdict["compl_tok"]), f"{verdict['secs']:.1f}",
        str(verdict["reason"]), str(verdict["content"]), verdict["original"],
    ]


def _table(rows: list[list[str]]) -> str:
    widths = [max(len(cell) for cell in column) for column in zip(HEAD, *rows)]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(line, widths)) for line in [HEAD, *rows]]
    return "\n".join(lines)


def _markdown(stamp: str, rows: list[list[str]], blocks: list[tuple[str, str, str]], smoke_line: str) -> str:
    out = [f"# Judge: {stamp}", "", smoke_line, "", "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    for turn_id, qwen, original in blocks:
        out += ["", f"## {turn_id}", "", "Qwen tool args:", "```text", qwen[:600], "```",
                "", "Original tool args:", "```text", original[:600], "```"]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--payloads", type=Path, default=Path("runs/qwen-replay/payloads.json"))
    args = parser.parse_args()

    results = [json.loads(line) for line in (args.run_dir / "results.jsonl").read_text().splitlines() if line.strip()]
    items = {item["id"]: item for item in json.loads(args.payloads.read_text())}

    smoke_line = "smoke: no result"
    rows, blocks, valid, seconds, tokens = [], [], 0, [], 0
    for result in results:
        if result["id"] == SMOKE_ID:
            verdict = _verdict(result, SMOKE_TOOLS, [])
            smoke_line = f"smoke: ok={verdict['ok']} tools={verdict['tools']} args_valid={verdict['args_ok']}"
            print(smoke_line)
            continue
        item = items.get(result["id"], {})
        if not item:
            print(f"warning: {result['id']} is not in {args.payloads}; tool names are unchecked", flush=True)
        original = [call.get("name") or "" for call in item.get("original_calls") or []]
        verdict = _verdict(result, (item.get("payload") or {}).get("tools") or [], original)
        rows.append(_row(verdict))
        valid += verdict["ok"]
        seconds.append(verdict["secs"])
        tokens += verdict["compl_tok"] if isinstance(verdict["compl_tok"], int) else 0
        blocks.append((result["id"], verdict["args_text"], "\n".join(
            f"{call.get('name')}: {call.get('args') if isinstance(call.get('args'), str) else json.dumps(call.get('args'), ensure_ascii=False)}"
            for call in item.get("original_calls") or [])))

    print(_table(rows) if rows else "no non-smoke results")
    mean = sum(seconds) / len(seconds) if seconds else 0.0
    print(f"valid tool calls {valid}/{len(rows)}, mean secs {mean:.1f}, total completion tokens {tokens}")
    (args.run_dir / "judge.md").write_text(_markdown(args.run_dir.name, rows, blocks, smoke_line))


if __name__ == "__main__":
    main()
