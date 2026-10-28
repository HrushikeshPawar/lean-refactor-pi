# arena-hybrids

Cross-run step hybrids, carry-over from an earlier submission, and the diff against it.

Entry point: `arena-hybrids` (`arena_hybrids.cli:main`), with the command `submit`.

Example:

	uv run arena-hybrids submit --name NAME --runs RUN_A RUN_B --previous PREV --no-hybrids

`submit` runs the same files and gates as `arena submit`. Hybrids are on by default, and `--no-hybrids` keeps one run's proof per row. `--previous` names an earlier submission. Rows that no named run verified carry its proof, and `diff.md` lists the rows that got worse. Nothing here contacts a network service.

Modules: `recombine.py` (step hybrids), `previous.py` (carry-over), `diff.py` and `submit.py`, which wraps the core build.

Core API it reads:

- `arena.submit.build_submission(..., refine=...)`: selection, gates, ledger and write. `refine` is the hook this addon uses.
- `arena.submit.select` (`LoadedRun`, `Selection`, `pool`, `_checked`) and `arena.submit.gates` (`static_gate`, `cold_gate`, `gate`, `cold_check`).
- `arena.submit.SubmitError` and `arena.package._jsonl`.
