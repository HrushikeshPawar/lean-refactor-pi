"""--code-open: the `run` tool's program runs as plain Node on this machine, not against the five harness tools alone.

The whole host is mounted read-write and the process namespace is shared: the program can read, write and run anything
the harness user can. Only credentials are hidden: key and token files are masked, and the extension drops key-like
environment variables. Programs start in a private writable copy (an overlay) of the theorem's Lean workspace, kept per
actor for the run on local disk (overlayfs cannot use the shared drive); the real workspace is still reachable.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from arena import engine

SANDBOX_FILE = "code-sandbox.json"
STANDALONE_FILE = "Arena/Target.lean"  # where a standalone theorem sits in its workspace
ACTOR = "@ACTOR@"  # the extension puts the actor id here
# Credentials under the home directory, masked when present; everything else stays visible.
SECRET_FILES = (".codex/auth.json", ".claude/.credentials.json", ".claude-personal/.credentials.json", ".modal.toml",
                ".netrc", ".config/gh/hosts.yml", ".kaggle/kaggle.json", ".cache/huggingface/token", ".npmrc",
                ".docker/config.json", ".git-credentials", ".pypirc", ".local/share/opencode/auth.json")
SECRET_DIRS = (".ssh", ".config/gcloud", ".config/opencode", ".aws")


def prepare(directory: Path, theorem: str) -> dict:
    """Write the run's sandbox description (bwrap argv with an actor placeholder) and return it."""
    row = engine.problem(theorem)
    workspace = Path(engine.workspace(row, *engine.versions(row)[0]))
    file = STANDALONE_FILE if engine.is_standalone(row) else row["file_path"]
    root = Path(os.environ.get("ARENA_CODE_ROOT", "/tmp")) / "arena-code" / directory.name
    root.mkdir(parents=True, exist_ok=True)  # a resumed run keeps each actor's files
    home = Path.home()
    masks: list[str] = []
    # bwrap mounts over real paths only, so a symlinked file or folder is masked where it really lives.
    for name in SECRET_FILES:
        if (home / name).is_file():
            masks += ["--ro-bind", "/dev/null", os.path.realpath(home / name)]
    for name in SECRET_DIRS:
        if (home / name).is_dir():
            masks += ["--tmpfs", os.path.realpath(home / name)]
    repo_env = Path(__file__).resolve().parents[1] / ".env"
    if repo_env.is_file():
        masks += ["--ro-bind", "/dev/null", str(repo_env)]
    actor = root / ACTOR
    project = actor / "project"
    node = Path(os.path.realpath(shutil.which("node") or "node"))
    argv = ["bwrap", "--die-with-parent", "--dev-bind", "/", "/", *masks,
            "--overlay-src", str(workspace), "--overlay", str(actor / "upper"), str(actor / "work"), str(project),
            "--chdir", str(project), str(node)]
    sandbox = {"argv": argv, "root": str(root), "actor": ACTOR, "project": str(project), "file": file}
    (directory / SANDBOX_FILE).write_text(json.dumps(sandbox, indent=1))
    return sandbox
