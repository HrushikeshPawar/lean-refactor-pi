"""Refreshes the strategy deck. agent-text/cards.json is the source of truth: every field of an existing card is kept.

The builder only (a) appends cards from NEW below with the next free S-number, (b) fills `effect`, `replaces` and
`verified` when a card lacks them, (c) takes `verified` from verify.json for ids it lists, and (d) rewrites cards.yaml
as a view of the deck. Ids are never renumbered. Running it twice gives byte-identical files.
Order after an edit: build_cards.py, verify_cards.py, build_cards.py, leak_check.py.
"""
import json, re, sys
from pathlib import Path
D = Path(__file__).parent
sys.path.insert(0, str(D))
import replaces

DECK = D.parents[1] / "agent-text" / "cards.json"
ID_FLOOR = 80  # S01-S80 were all handed out once; a retired number is never reused

# New cards, written without a number: dict(id="slug", title=..., when=..., how=..., before=..., after=..., tags=[...],
# goal_tags=[...], at={}, version_notes=..., move_class=..., source=..., plus optional proof_signals / move).
NEW: list[dict] = []

def sign(down, up, n):
    if n < 3: return "unknown"
    if down / n >= 0.7: return "down"
    if up / n >= 0.7: return "up"
    return "mixed"

def effect_of(move_class, stats):
    s = stats.get(move_class) if move_class else None
    eff = {"tokens": "unknown", "heartbeats": {b: "unknown" for b in ("opening", "middle", "closing")}, "confidence": "low"}
    if s:
        pos = s["positions"]
        tk = {k: sum(pos[b]["tokens"][k] for b in pos) for k in ("n", "down", "up")}
        eff["tokens"] = sign(tk["down"], tk["up"], tk["n"])
        for b in eff["heartbeats"]:
            h = pos.get(b, {}).get("heartbeats")
            if h: eff["heartbeats"][b] = sign(h["down"], h["up"], h["n"])
        eff["confidence"] = "high" if s["count"] >= 50 else "medium" if s["count"] >= 10 else "low"
    hb = {v for v in eff["heartbeats"].values() if v != "unknown"}
    eff["note"] = ("Heartbeat effect depends on where in the proof the edit sits; profile before deciding." if len(hb) > 1
        else "Heartbeat direction is the same at every position with data." if hb
        else "Too little mined evidence; measure with the profiler.")
    return eff

def next_number(deck):
    return max([ID_FLOOR] + [int(c["id"][1:3]) for c in deck]) + 1

def merge(deck, new, stats, ver):
    """Return the deck with `new` cards appended and derived fields filled; existing fields are never overwritten."""
    deck = [dict(c) for c in deck]
    have = {c["id"].split("-", 1)[1] for c in deck}
    for c in new:
        if c["id"] in have: continue
        c = dict(c); slug = c["id"]
        c["id"] = f"S{next_number(deck):02d}-{slug}"
        c.setdefault("move_class", "")
        c.setdefault("version_notes", "Stable across 4.25-4.33 as far as known.")
        c.setdefault("replaces", replaces.REPLACES.get(slug) or replaces.derive(c["before"], c["after"]))
        deck.append(c); have.add(slug)
    for c in deck:
        c.setdefault("effect", effect_of(c.get("move_class"), stats))
        c.setdefault("verified", {})
        c["verified"] = {**c["verified"], **{f"v{tc}": v[c["id"]] for tc, v in ver.items() if c["id"] in v}}
    return deck

def emit(v, ind=0):
    p = " " * ind
    if isinstance(v, dict):
        out = []
        for k, x in v.items():
            if isinstance(x, (dict, list)) and x:
                out.append(f"{p}{k}:\n{emit(x, ind + 2)}")
            else:
                out.append(f"{p}{k}: {scalar(x, ind + 2)}")
        return "\n".join(out)
    if isinstance(v, list):
        return "\n".join(f"{p}- {scalar(x, ind + 2)}" if not isinstance(x, dict) else f"{p}-\n{emit(x, ind + 2)}" for x in v)
def scalar(x, ind):
    if isinstance(x, str):
        if "\n" in x:
            return "|-\n" + "\n".join(" " * ind + l if l else "" for l in x.split("\n"))
        return json.dumps(x, ensure_ascii=False)
    if isinstance(x, list):
        return json.dumps(x, ensure_ascii=False)
    if isinstance(x, dict):
        return "{}"
    return json.dumps(x)

def main():
    deck = json.loads(DECK.read_text(encoding="utf-8"))["cards"]
    ver = json.loads((D / "verify.json").read_text()) if (D / "verify.json").exists() else {}
    stats = json.loads((D / "move-stats.json").read_text())["moves"]
    pool = merge(deck, NEW, stats, ver)
    (D / "cards.yaml").write_text("# Generic Lean 4 proof-golfing strategy bank. See README.md.\ncards:\n" + "\n".join(emit([c], 2) for c in pool) + "\n", encoding="utf-8")
    DECK.write_text(json.dumps({"cards": pool}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(pool))

if __name__ == "__main__":
    main()
