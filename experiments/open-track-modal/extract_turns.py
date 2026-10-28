"""Extract (request payload, original reply) pairs from a journaled run for qwen_batch.py.

  uv run python experiments/open-track-modal/extract_turns.py RUN --list
  uv run python experiments/open-track-modal/extract_turns.py RUN --pick 20 [--orch 3] [--max-prompt-chars 350000] [--out runs/qwen-replay/payloads.json]

Every model request of the run is one payload (all Pi sessions, journal order). A payload continues a chain when
its messages extend the chain's last payload. The original reply of a payload is the assistant message that the
next payload of its chain appends. Turn numbers are not used: they mix sessions.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from arena.replay import load_run  # noqa: E402


def _dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _names(payload: dict) -> set[str]:
    return {(tool.get("function") or {}).get("name") or "" for tool in payload.get("tools") or []}


def _calls(message: dict | None) -> list[dict]:
    if not message:
        return []
    return [
        {"name": (call.get("function") or {}).get("name") or "", "args": (call.get("function") or {}).get("arguments")}
        for call in message.get("tool_calls") or []
    ]


def _payloads(run) -> list[dict]:
    found = []
    for turn in run.turns:
        hook = turn.request.get("post_hook")
        if isinstance(hook, str):
            hook = json.loads(hook)
        if isinstance(hook, dict):
            found.append(hook)
    return found


def _chains(payloads: list[dict]) -> list[list[int]]:
    """Chains of payload indexes. A payload joins the chain whose last payload its messages extend, most recent first."""
    chains: list[list[int]] = []
    for index, payload in enumerate(payloads):
        messages = payload.get("messages") or []
        best = None
        for number, chain in enumerate(chains):
            last = payloads[chain[-1]]
            prior = last.get("messages") or []
            if len(messages) <= len(prior) or _names(last) != _names(payload):
                continue
            if _dumps(messages[: len(prior)]) != _dumps(prior):
                continue
            if best is None or chain[-1] > chains[best][-1]:
                best = number
        if best is None:
            chains.append([index])
        else:
            chains[best].append(index)
    return chains


def _records(run_name: str) -> tuple[list[dict], list[list[int]]]:
    """One record per payload, in journal order, and the chains as lists of record indexes."""
    payloads = _payloads(load_run(run_name))
    chains = _chains(payloads)
    records: list[dict | None] = [None] * len(payloads)
    for number, chain in enumerate(chains):
        for pos, index in enumerate(chain):
            payload = payloads[index]
            original = None
            if pos + 1 < len(chain):
                reply = payloads[chain[pos + 1]]["messages"][len(payload.get("messages") or [])]
                if isinstance(reply, dict) and reply.get("role") == "assistant":
                    original = reply
            records[index] = {
                "index": index,
                "chain": number,
                "pos": pos,
                "role": "orchestrator" if "delegate" in _names(payload) else "worker",
                "chars": len(_dumps(payload.get("messages") or [])),
                "payload": payload,
                "original": original,
                "original_calls": _calls(original),
            }
    return [record for record in records if record], chains


def _quantiles(items: list[dict], count: int) -> list[dict]:
    """`count` items spread evenly over `items`, so early, mid and late positions are all covered."""
    n = len(items)
    return [items[(2 * j + 1) * n // (2 * count)] for j in range(count)]


def _spread(groups: dict[int, list[dict]], count: int) -> list[dict]:
    """Up to `count` items: an even share from each chain (water-filled), spread over that chain's positions."""
    order = sorted(groups, key=lambda number: len(groups[number]))
    chosen, remaining = [], count
    for left, number in enumerate(order):
        take = min(len(groups[number]), remaining // (len(order) - left))
        remaining -= take
        chosen += _quantiles(groups[number], take)
    return chosen


def _list(records: list[dict], chains: list[list[int]]) -> None:
    for record in records:
        names = ",".join(call["name"] for call in record["original_calls"]) or "-"
        print(
            f"{record['index']} c{record['chain']} {record['role']} p{record['pos']} "
            f"msgs={len(record['payload'].get('messages') or [])} chars={record['chars']} original={names}"
        )
    for role in ("orchestrator", "worker"):
        lengths = [len(chain) for chain in chains if records[chain[0]]["role"] == role]
        print(f"summary {role}: {len(lengths)} chains, lengths {lengths}")


def _pick(run_name: str, records: list[dict], count: int, orch: int, max_chars: int) -> list[dict]:
    eligible: dict[str, dict[int, list[dict]]] = {"orchestrator": {}, "worker": {}}
    for record in records:
        if record["original_calls"] and record["chars"] <= max_chars:
            eligible[record["role"]].setdefault(record["chain"], []).append(record)
    picked = _spread(eligible["orchestrator"], min(orch, count))
    picked += _spread(eligible["worker"], count - len(picked))
    if len(picked) < count:
        print(f"warning: only {len(picked)} of {count} payloads are eligible", file=sys.stderr)
    items = []
    for record in sorted(picked, key=lambda record: record["index"]):
        names = ",".join(call["name"] for call in record["original_calls"]) or "-"
        print(f"{run_name}-c{record['chain']}-p{record['pos']} {record['role']} chars={record['chars']} original={names}")
        items.append({
            "id": f"{run_name}-c{record['chain']}-p{record['pos']}",
            "role": record["role"],
            "payload": record["payload"],
            "original": record["original"],
            "original_calls": record["original_calls"],
        })
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run")
    parser.add_argument("--list", action="store_true", help="print one line per payload and a chain summary")
    parser.add_argument("--pick", type=int, help="number of payloads to extract")
    parser.add_argument("--orch", type=int, default=3, help="how many of --pick are orchestrator payloads")
    parser.add_argument("--max-prompt-chars", type=int, default=350000)
    parser.add_argument("--out", default=str(ROOT / "runs/qwen-replay/payloads.json"))
    args = parser.parse_args()
    if bool(args.list) == (args.pick is not None):
        parser.error("give exactly one of --list or --pick N")

    records, chains = _records(args.run)
    if args.list:
        _list(records, chains)
        return

    items = _pick(args.run, records, args.pick, args.orch, args.max_prompt_chars)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    print(f"wrote {len(items)} payloads to {out}")


if __name__ == "__main__":
    main()
