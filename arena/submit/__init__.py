"""Prepare a competition submission. The owner uploads the files; nothing here contacts the network."""

from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from arena.engine import ROOT, RUNS_ROOT
from arena.package import (
    CEILING_USD,
    RUNS,
    _git,
    build_archive,
    load_manifest,
    reproduce_text,
    submodule_pins,
)
from arena.submit import ledger
from arena.submit.emit import blocked, manifest_document, write
from arena.submit.gates import cold_check as default_cold_check
from arena.submit.select import LoadedRun, Selection, SubmitError, load_runs, resolve_runs, select_rows

__all__ = ["Refine", "SubmissionResult", "SubmitError", "build_submission"]

# An add-on's hook between selection and the ledger. It receives the selection, the manifest, the
# loaded runs and the cold checker, and returns the changed selection plus an optional per-row
# attempt log for the manifest.
Refine = Callable[
    [Selection, dict[str, dict], list[LoadedRun], Callable[[str, str], dict]],
    tuple[Selection, list[dict] | None],
]

_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


@dataclass
class SubmissionResult:
    directory: Path
    code: int
    blocked: list[dict] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)  # rows no candidate of which passed every gate


def archive_commit(repo: Path, ref: str | None) -> str:
    """Resolve `ref` to the commit to archive, or refuse with a message naming the problem."""
    if not ref:
        raise SubmitError("--archive needs --commit REF")
    try:
        commit = _git(repo, "rev-parse", "--verify", ref + "^{commit}").strip()
        head = _git(repo, "rev-parse", "HEAD").strip()
        subject = _git(repo, "log", "-1", "--format=%s", commit).strip()
        parents = _git(repo, "rev-list", "--parents", "-n", "1", commit).split()[1:]
        dirty = commit == head and bool(_git(repo, "status", "--porcelain").strip())
    except (subprocess.CalledProcessError, OSError) as error:
        raise SubmitError(f"cannot resolve --commit {ref}: {error}") from error
    # A PR merge on main (two parents, e.g. tag v9) is a code commit; only GitButler's own merge is refused.
    if subject == "GitButler Workspace Commit" or (len(parents) > 1 and "gitbutler" in subject.lower()):
        raise SubmitError(f"--commit {ref} ({commit[:12]}) is a GitButler workspace merge commit, not a code commit")
    if dirty:
        raise SubmitError(f"--commit {ref} is HEAD and the working tree is dirty; commit or stash first")
    return commit


def _one_run_per_row(loaded: list[LoadedRun]) -> None:
    owner: dict[str, str] = {}
    for run in loaded:
        if run.reason is not None or run.theorem is None:
            continue
        if run.theorem in owner:
            raise SubmitError(f"row {run.theorem} has two runs: {owner[run.theorem]} and {run.run_id}; name one")
        owner[run.theorem] = run.run_id


def _replace(directory: Path, overwrite: bool) -> None:
    if directory.exists():
        if not overwrite:
            raise SubmitError(f"{directory} already exists")
        shutil.rmtree(directory)
    directory.mkdir(parents=True)


def build_submission(
    name: str,
    runs: list[str],
    max_cold: int = 5,
    ceiling_usd: float = CEILING_USD,
    discover: bool = False,
    archive: bool = False,
    commit: str | None = None,
    single_run: bool = True,
    overwrite: bool = False,
    cold_check=None,
    memory_reader=None,
    runs_root: Path = RUNS,
    output_root: Path | None = None,
    manifest_path: Path | None = None,
    repo: Path = ROOT,
    progress: Callable[[dict], None] | None = None,
    refine: Refine | None = None,
) -> SubmissionResult:
    """Select, gate and write `runs/submission/<name>/`. Exit code 0 passes; 1 is blocked.

    `cold_check` and `memory_reader` are injection points. The default cold check runs Lean,
    one proof at a time. `refine` lets an add-on change the selection before the ledger reads it.
    Each row comes from one named run (`single_run`); two runs for one row raise `SubmitError`.
    `archive` needs `commit`, a code commit that is not a GitButler workspace merge.
    A blocked submission writes only `blocked.json`, beside the files of an existing submission
    of the same name when there is one (it is left intact).
    """
    if not _NAME.fullmatch(name):
        raise SubmitError("invalid submission name")
    if max_cold < 1:
        raise SubmitError("max_cold must be at least 1")
    destination_root = output_root or (RUNS_ROOT / "submission")
    destination = destination_root / name
    if destination.exists() and not overwrite:
        raise SubmitError(f"{destination} already exists")
    archive_sha = archive_commit(repo, commit) if archive else None
    manifest = load_manifest(manifest_path)
    run_ids = resolve_runs(list(runs), runs_root)
    checker = cold_check or (lambda theorem, proof: default_cold_check(theorem, proof, memory_reader=memory_reader))
    loaded, rejected_runs = load_runs(run_ids, runs_root)
    if single_run:
        _one_run_per_row(loaded)
    selection = select_rows(manifest, loaded, checker, max_cold, progress)
    hybrid_attempts = None
    if refine is not None:
        selection, hybrid_attempts = refine(selection, manifest, loaded, checker)
    chosen = selection.rows
    named = set(run_ids)
    problems, spend_blocks = ledger.build(chosen, runs_root, ceiling_usd, discover, named)
    # A row whose candidates all failed a gate is skipped and the others are still submitted; only a ceiling
    # problem, or no row passing at all, blocks the file.
    skipped = sorted({item["row"] for item in selection.blocked if item.get("row")})
    blocked_rows = spend_blocks + (list(selection.blocked) if not chosen else [])
    # Unknown provenance rejects the run from the pool. It is reported on the file that gets
    # written, and it blocks the file only when a row is already blocked.
    if blocked_rows:
        for item in rejected_runs:
            blocked_rows.append(
                {
                    "row": None,
                    "candidate": None,
                    "reasons": [f"{item['run_id']}: {reason}" for reason in item["reasons"]],
                }
            )
    if blocked_rows:
        # A blocked build never removes an earlier good submission: `blocked.json` goes beside
        # its files, and the next passing build replaces the whole directory.
        blocked(destination, blocked_rows)
        return SubmissionResult(destination, 1, blocked_rows, selection.missing, [], skipped)
    provenance = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "ceiling_usd": ceiling_usd,
        "runs": run_ids,
        "problems": problems,
        "missing": selection.missing,
        "rejected": selection.rejected + list(selection.blocked),
        "skipped_rows": skipped,
        "rejected_runs": rejected_runs,
    }
    document = manifest_document(
        name, run_ids, chosen, problems, selection.rejected + list(selection.blocked), selection.missing, rejected_runs,
        hybrid_attempts, skipped,
    )
    _replace(destination, overwrite)
    write(destination, chosen, document, provenance)
    if archive:
        commit = archive_sha
        toolchains = [
            version
            for row in chosen
            for pair in row.get("source_versions") or []
            for version in pair[:1]
            if isinstance(version, str)
        ]
        text = reproduce_text(commit, run_ids, submodule_pins(repo, commit), toolchains, name)
        (destination / "REPRODUCE.md").write_text(text, encoding="utf-8")
        build_archive(repo, commit, destination / "code.zip", text)
    return SubmissionResult(destination, 0, [], selection.missing, chosen, skipped)
