# arena-hybrids

Entry point: `uv run arena-hybrids submit --name NAME --runs RUN... [--previous PREV] [--no-hybrids]`.

Cross-run step hybrids (`arena_hybrids/recombine.py`), carrying an earlier submission's proofs (`previous.py`), and the `diff.md` against it (`diff.py`). `submit.py` wraps the core build.

Core APIs read:
- `arena.submit.build_submission(..., refine=...)`: selection, gates, ledger and write; `refine` is the hook this add-on uses.
- `arena.submit.select` (`LoadedRun`, `Selection`, `pool`, `_checked`), `arena.submit.gates` (`static_gate`, `cold_gate`, `gate`, `cold_check`).
- `arena.submit.SubmitError`, `arena.package._jsonl`.
