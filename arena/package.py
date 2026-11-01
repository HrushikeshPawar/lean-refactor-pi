"""Shared submission helpers: hashes, the manifest, charged attempts, the code archive and its reproduce text.

`arena submit` prepares the upload. Nothing here uploads anything.
"""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from arena.engine import RUNS_ROOT, benchmark_path
from arena.spend import ledger_spend, session_spend

CEILING_USD = 3.0  # closed-track per-problem ceiling over every call of every run of that problem
RUNS = RUNS_ROOT / "pi-budget"
DEPENDENCY_FILES = (
    "pyproject.toml",
    "uv.lock",
    "requirements.txt",
    "packages/arena-pi/package.json",
    "packages/arena-pi/package-lock.json",
    "packages/arena-pi/pnpm-lock.yaml",
    "packages/arena-pi/bun.lock",
    ".gitmodules",
)


class PackageError(Exception):
    """Staging must stop: budget, eligibility or input problems the operator has to resolve."""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _jsonl(path: Path) -> list[dict]:
    rows = []
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def load_manifest(path: Path | None = None) -> dict[str, dict]:
    path = path or benchmark_path()
    rows = _jsonl(path)
    if not rows:
        raise PackageError(f"manifest {path} is missing or empty")
    return {row["name"]: row for row in rows}


# ---- per-run audit -------------------------------------------------------------------------------


def attempts(directory: Path) -> dict:
    """Every charged API attempt of one run, joined to the trace journal."""
    cost = _jsonl(directory / "cost-ledger.jsonl")
    journal = _jsonl(directory / "trace-journal.jsonl")
    requests = {row.get("id"): row for row in journal if row.get("kind") == "request"}
    responses = {row.get("id"): row for row in journal if row.get("kind") == "response"}
    rows, spent = [], 0.0
    for event in cost:
        key = str(event.get("id"))
        if event.get("kind") == "settle":
            usd = float(event.get("usd") or 0)
            spent += usd
            request = requests.get(event.get("id")) or {}
            response = responses.get(event.get("id")) or {}
            rows.append(
                {
                    "id": key,
                    "ts": event.get("ts"),
                    "usd": usd,
                    "usage_known": event.get("usage_known") is not False,
                    "tokens": event.get("tokens"),
                    "retry_of": request.get("retry_of"),
                    "journaled": bool(request),
                    "model": request.get("model"),
                    "response_id": response.get("response_id"),
                    "response_model": response.get("response_model"),
                    "stop_reason": response.get("stop_reason"),
                }
            )
    # Never report less than Pi's own session total.
    session = session_spend(directory)
    recon = ledger_spend(cost, session["usd"] if session else None)
    spent = max(spent, recon["spent_usd"])
    return {
        "settles": rows,
        "spent_usd": spent,
        "unsettled_usd": recon["gap_usd"],
        "reconciliation": recon,
        "total_usd": spent,
        "retries": sum(1 for r in rows if r["retry_of"]),
        "journal_requests": len(requests),
    }


def trace_ids(directory: Path, config: dict) -> list[str]:
    """Trace IDs recorded locally in the run config and the trace journal."""
    found = set(config.get("trace_ids") or [])
    for row in _jsonl(directory / "trace-journal.jsonl"):
        for key in ("trace_id", "traceId"):
            if row.get(key):
                found.add(row[key])
    return sorted(found)


# ---- code archive ----------------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def reproduce_text(commit: str, run_ids: list[str], submodules: list[str], toolchains: list[str], name: str) -> str:
    runs = " ".join(run_ids)
    modules = "\n".join(f"- `{line}`" for line in submodules) or "- none recorded"
    return f"""# Reproduce the submission

Archive of harness commit `{commit}` (`git archive`, read-only). Staging name: `{name}`.

## Pinned inputs

- Lean toolchains used by the submitted proofs: {", ".join(sorted(set(toolchains))) or "see provenance.json"}
- Submodule revisions (not contained in the archive; fetch them at exactly these commits):
{modules}
- Dependency files from the repository root are included unchanged (`.gitmodules`, `packages/arena-pi/package.json`
  and any lock files present at the commit).
- Pi extension: `packages/arena-pi/`.
- Start at the top-level `README.md` of the archive.

## Regenerate `proofs.jsonl`

1. Provision the pinned workspaces (`arena provision`) for each benchmark row.
2. Re-run each problem with `arena run` or `arena campaign`, or reuse the recorded run
   directories listed in `provenance.json`.
3. Prepare the files: `uv run arena submit --name {name} --runs {runs}`

This prepares files only. The owner uploads. `provenance.json` joins each proof's sha256 to its run,
candidate, model and every charged API attempt.
"""


ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


def build_archive(repo: Path, commit: str, destination: Path, readme: str) -> dict:
    """`git archive <commit>` as a zip whose top-level README.md is `readme`; the repository is not modified.

    The Space accepts only such a zip. Entries are sorted with a fixed timestamp. Symlinks and other
    non-file entries are refused, and `readme` replaces the commit's own README.md so no name repeats.
    """
    commit = _git(repo, "rev-parse", "--verify", commit + "^{commit}").strip()
    raw = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar", commit], check=True, capture_output=True
    ).stdout
    data: dict[str, bytes] = {}
    modes: dict[str, int] = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as source:
        for member in source:
            if member.isdir():
                continue
            if not member.isfile():
                raise PackageError(f"{member.name} is not a regular file; the code archive refuses symlinks")
            if member.name.startswith("/") or ".." in PurePosixPath(member.name).parts:
                raise PackageError(f"unsafe path {member.name!r} in the code archive")
            data[member.name] = source.extractfile(member).read()
            modes[member.name] = member.mode & 0o777
    data["README.md"] = readme.encode()
    modes["README.md"] = 0o644
    present = [p for p in DEPENDENCY_FILES if p in data]
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as out:
        for name in sorted(data):
            info = zipfile.ZipInfo(name, date_time=ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = modes[name] << 16
            out.writestr(info, data[name])
    return {
        "commit": commit,
        "path": str(destination),
        "dependency_files": present,
        "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
    }


def submodule_pins(repo: Path, commit: str) -> list[str]:
    try:
        tree = _git(repo, "ls-tree", "-r", commit)
    except (subprocess.CalledProcessError, OSError):
        return []
    return [f"{line.split()[3]} @ {line.split()[2]}" for line in tree.splitlines() if line.startswith("160000")]
