# Lean golf strategy bank

Question. Does a bank of generic proof-golfing cards, each with a measured effect by proof position, help workers shorten proofs without leaking benchmark specifics?

Setup. the live 18-card deck is `../../agent-text/cards.json` (read by `arena/patterns.py`; source of truth, ids never renumbered); `cards.yaml` is a generated view of it. `mine_moves.py` mines (parent, child) pairs under `runs/pi-budget/*` into aggregate counts per move class and position (`move-stats.json`); `build_cards.py` appends cards from its `NEW` list, fills a missing effect from those counts and takes `verified` from `verify.json`, never overwriting a curated field; `verify_cards.py` compiles every before/after example in the PutnamBench workspaces (v4.25.0, v4.26.0, v4.27.0); `leak_check.py` fails on any benchmark identifier or 25+ character substring of a benchmark proof. Order after any edit: `build_cards.py`, `verify_cards.py`, `build_cards.py`, `leak_check.py`. Retrieval ranks by the `replaces` regexes in `replaces.py`, then by tags.

Result. The cards are in use through `arena/patterns.py`. Effect labels are `down`/`up` when at least 70% of mined diffs share a sign, `mixed` otherwise, `unknown` under 3 diffs; confidence comes from the class count (50 high, 10 medium). Pairs were chosen because the child improved, so signs lean toward `down`, and heartbeat signs are noisy. No run id: the data is the whole `runs/pi-budget` tree at mining time.

Verdict. Kept as the card source for the strategy-bank feature. The cards carry no numbers and no benchmark text, and the leak check gates every edit. Do not import `mine_moves.py` from other scripts; it re-mines `runs/` and overwrites `move-stats.json` at import.
