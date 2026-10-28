"""`arena-hybrids submit`: the core submission plus cross-run hybrids and the diff against an earlier one."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from arena.engine import RUNS_ROOT
from arena.submit import SubmissionResult, build_submission
from arena.submit.select import Selection, SubmitError
from arena_hybrids.diff import diff_submissions
from arena_hybrids.previous import carry, load_previous
from arena_hybrids.recombine import recombine


def _hybrid_files(directory: Path, chosen: list[dict], baseline: list[dict]) -> None:
    """When a row was recombined: the proofs before recombination, and each accepted hybrid's proof."""
    if not any(row.get("origin") == "submit_merge" for row in chosen):
        return
    lines = [
        json.dumps({"name": row["name"], "proof": row["proof"]}, ensure_ascii=False)
        for row in sorted(baseline, key=lambda row: row["name"])
    ]
    (directory / "proofs-no-hybrids.jsonl").write_text(("\n".join(lines) + "\n") if lines else "", encoding="utf-8")
    hybrids = directory / "hybrids"
    hybrids.mkdir(exist_ok=True)
    for row in chosen:
        if row.get("origin") == "submit_merge":
            accepted = row.get("accepted_hybrids") or [
                {"hybrid_id": row.get("hybrid_id") or row["name"], "proof": row["proof"]}
            ]
            for hybrid in accepted:
                (hybrids / f"{hybrid['hybrid_id']}.lean").write_text(hybrid["proof"], encoding="utf-8")


def _diff_files(directory: Path, diff: dict) -> None:
    (directory / "diff.json").write_text(
        json.dumps({key: value for key, value in diff.items() if key != "text"}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (directory / "diff.md").write_text(diff["text"], encoding="utf-8")


def build_hybrid_submission(
    name: str,
    runs: list[str],
    *,
    previous: str | None = None,
    hybrids: bool = True,
    max_hybrids: int = 20,
    output_root: Path | None = None,
    progress: Callable[[dict], None] | None = None,
    **kwargs,
) -> SubmissionResult:
    """Build with the add-on's steps. `kwargs` go to the core `build_submission`.

    `previous` names an earlier submission under `output_root`: its proofs fill rows no named run
    verified, and `diff.md` compares the new rows with its proofs. `hybrids` swaps cheaper steps
    between runs, cold-checking at most `max_hybrids` per row.
    """
    kwargs.setdefault("single_run", False)
    if max_hybrids < 0:
        raise SubmitError("max_hybrids cannot be negative")
    destination_root = output_root or (RUNS_ROOT / "submission")
    previous_dir = None
    previous_rows: dict[str, dict] = {}
    if previous is not None:
        previous_dir = destination_root / previous
        if not previous_dir.is_dir():
            raise SubmitError(f"no previous submission {previous}")
        previous_rows = load_previous(previous_dir)
    baseline: list[dict] = []

    def refine(
        selection: Selection, manifest: dict[str, dict], loaded: list, checker: Callable[[str, str], dict]
    ) -> tuple[Selection, list[dict] | None]:
        carried = carry(selection, manifest, loaded, checker, previous_rows, progress)
        baseline.extend(carried.rows)
        if not hybrids:
            return carried, None
        rows, attempts = recombine(carried.rows, manifest, loaded, max_hybrids, checker)
        return Selection(rows, carried.blocked, carried.missing, carried.rejected), attempts

    result = build_submission(name, runs, output_root=output_root, progress=progress, refine=refine, **kwargs)
    if result.code != 0:
        return result
    _hybrid_files(result.directory, result.rows, baseline)
    _diff_files(result.directory, diff_submissions(result.rows, previous_dir))
    return result
