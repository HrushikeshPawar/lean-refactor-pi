"""Count a candidate's tokens the way the leaderboard does and estimate its score, without Lean.

Usage (from the repo root): uv run --no-sync python experiments/proof-swarm/kit/tok.py <row-dir> <cand-file> [heartbeats]

Prints the official proof token count, the tokens on each proof line, the change against best.lean, and the
estimated score at the given heartbeats (default: best.lean's heartbeats, i.e. if heartbeats do not move).
It is free and instant: use it before every compile to check that a change saves what you think it saves.
"""

import json
import sys
from pathlib import Path

from arena.engine import _proof_length
from arena.scoring import exchange_rates, local_proxy


def main() -> None:
    if len(sys.argv) not in (3, 4):
        print(__doc__)
        sys.exit(2)
    row_dir, cand = Path(sys.argv[1]), Path(sys.argv[2])
    row = (row_dir / "row.txt").read_text().strip()
    best_file = row_dir / "best.json"  # absent until a first proof passes (from-scratch runs)
    best = json.loads(best_file.read_text()) if best_file.exists() else {"tokens": 0, "hb": 0, "proxy": "none yet"}
    proof = cand.read_text()
    tokens = _proof_length(proof)
    heartbeats = int(sys.argv[3]) if len(sys.argv) == 4 else best["hb"] or 1000
    rates = exchange_rates(row, 1)
    estimate = local_proxy(row, tokens, heartbeats, {"measure": {"passed": True}})

    print(f"{cand.name}: {tokens} tokens ({tokens - best['tokens']:+d} vs best {best['tokens']})")
    hb_note = "best's heartbeats" if len(sys.argv) == 3 else "given heartbeats"
    print(f"estimated score at {heartbeats} HB ({hb_note}): {estimate:.2f} (best {best['proxy']})")
    per_100 = rates["points_per_100_heartbeats"]
    print(f"rates here: 1 token = {rates['points_per_token']} points, 100 HB = {per_100} points, "
          f"so 100 HB = {per_100 / rates['points_per_token']:.1f} tokens")
    # Per line: the official count of the proof up to each line, differenced, so the lines add up to the total.
    source = proof.splitlines()
    print("tokens per proof line (a dotted name such as Nat.sInf_mem is one token):")
    previous = 0
    for number in range(1, len(source) + 1):
        try:
            count = _proof_length("\n".join(source[:number]))
        except ValueError:  # the statement has not reached its `:=` yet, so no proof tokens so far
            continue
        if count > previous:
            print(f"  L{number:<3} {count - previous:3d}  {source[number - 1].strip()[:90]}")
        previous = count


if __name__ == "__main__":
    main()
