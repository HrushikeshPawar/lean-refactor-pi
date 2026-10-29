"""Offline report: did shown strategy cards lead to attempts that use the card's move, and to new run bests?

Usage: uv run python tools/card_effect.py <run_dir>...

Shows come from the `card_shown` rows in a run's ledger.jsonl. Old runs have none; for them the report falls back to
`patterns-seen/<actor>.json` membership with the time unknown, so every attempt by that actor counts (marked "no time").
A card's move is the words its `after` example adds over its `before`, and an attempt uses it only when it has all of
them; cards whose move is only generic words, or that only remove code, cannot be detected and are listed as excluded.
A move workers write anyway is not the card's doing, so each card's rate after the show is printed next to two
baselines: the same actors before the show, and actors never shown the card. Only a rate well above both credits it.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CARDS = Path(__file__).resolve().parents[1] / "agent-text/cards.json"
WORD = re.compile(r"[A-Za-z_][\w'!?]*|<;>|[·⟨]")
GENERIC = frozenset({
    "exact", "simp", "rw", "intro", "at", "by", "only", "using", "h", "id", "inl", "inr", "_", "·", "⟨", "rfl",
    "have", "apply", "obtain", "show", "fun", "with", "simpa", "refine", "omega", "norm_num", "constructor", "x", "hx",
})


def moves(card: dict) -> set[str]:
    return set(WORD.findall(card["after"])) - set(WORD.findall(card["before"])) - GENERIC


def uses(move: set[str], proof: str) -> bool:
    return all(re.search(rf"(?<![\w.']){re.escape(word)}(?![\w'])", proof) for word in move)


def jsonl(path: Path) -> list[dict]:
    try:
        return [json.loads(line) for line in path.read_text().splitlines() if line.startswith("{")]
    except OSError:
        return []


def shows(directory: Path) -> list[tuple[str, str, float | None, str]]:
    """(card, actor, ts or None, how) for every show; patterns-seen only when the ledger has no show rows."""
    rows = [(r["card"], r["actor"], r["ts"], r["how"]) for r in jsonl(directory / "ledger.jsonl")
            if r.get("kind") == "card_shown"]
    if rows:
        return rows
    return [(card, file.stem, None, "seen") for file in sorted((directory / "patterns-seen").glob("*.json"))
            for card in json.loads(file.read_text())]


def report(directory: Path, cards: dict[str, dict]) -> list[str]:
    ideas = [r for r in jsonl(directory / "ideas.jsonl") if r.get("actor")]
    shown = shows(directory)
    out = [f"== {directory.name}: {len(shown)} shows, {len(ideas)} attempts"]
    if shown and shown[0][2] is None:
        out.append("   NO SHOW ROWS (old run): patterns-seen membership, show time unknown, every attempt by the actor counts")
    by_card = defaultdict(list)
    for card, actor, ts, how in shown:
        by_card[card].append((actor, ts, how))
    excluded = []
    for card_id in sorted(by_card):
        move = moves(cards[card_id]) if card_id in cards else set()
        if not move:
            excluded.append(card_id)
            continue
        rows = by_card[card_id]
        times = [ts for _a, ts, _h in rows if ts is not None]
        first = {}
        for actor, ts, _how in rows:
            first[actor] = None if ts is None or actor in first and first[actor] is None else min(ts, first.get(actor, ts))
        tally = {"after": [0, 0, 0], "before": [0, 0, 0], "unshown": [0, 0, 0]}
        for idea in ideas:
            proof = directory / "proofs" / f"{idea.get('proof')}.lean"
            if not proof.is_file():
                continue
            actor = idea["actor"]
            group = "unshown" if actor not in first else "after" if first[actor] is None or idea["ts"] >= first[actor] else "before"
            used = uses(move, proof.read_text())
            tally[group][0] += 1
            tally[group][1] += used
            tally[group][2] += used and bool(idea.get("new_best"))
        when = f"first {min(times):.0f} last {max(times):.0f}" if times else "no time"
        rates = "; ".join(f"{group} {u}/{n}" + (f" ({100 * u // n}%)" if n else "") + (f", {b} new best" if b else "")
                          for group, (n, u, b) in tally.items())
        out.append(f"   {card_id}: {len(first)} actors, {len(rows)} shows ({when}); move {sorted(move)}: {rates}")
    if excluded:
        out.append(f"   excluded (move generic or removal-only): {', '.join(excluded)}")
    return out


def main(paths: list[str]) -> None:
    cards = {card["id"]: card for card in json.loads(CARDS.read_text())["cards"]}
    for path in paths:
        print("\n".join(report(Path(path), cards)))


if __name__ == "__main__":
    main(sys.argv[1:])
