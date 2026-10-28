"""The vendored full-payload patch for the Langfuse Pi plugin 0.1.2, and its check."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATCH_PATH = HERE.parent / "extension/patches/langfuse-pi-observability-plugin-0.1.2-full-payload.patch"
PATCH_SHA256 = "c6cd7f65e03dde13f1b25a33a2ca1e8cc69b3b6511a9aa3d6fc0136b8a7625af"
PLUGIN_VERSION = "0.1.2"
INSTALLED_PLUGIN = Path.home() / ".pi/agent/npm/node_modules/@langfuse/pi-observability-plugin"
ORIG_PLUGIN = Path.home() / ".pi/agent/patches/pi-observability-plugin.orig-0.1.2"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _expected_source(orig: Path, patch: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "plugin"
        shutil.copytree(orig, dest)
        proc = subprocess.run(
            ["patch", "-p1", "--batch", "--forward", "-i", str(patch)], cwd=dest, text=True, capture_output=True
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(detail or "plugin patch did not apply")
        return (dest / "src/index.ts").read_text()


def plugin_problems(installed: Path | None = None, orig: Path | None = None, patch: Path | None = None) -> list[str]:
    """Empty when `installed` is exactly the vendored patch applied to the 0.1.2 backup."""
    installed = installed or INSTALLED_PLUGIN
    orig = orig or ORIG_PLUGIN
    patch = patch or PATCH_PATH
    problems = []
    if not patch.is_file():
        return [f"vendored plugin patch is missing: {patch}"]
    digest = _sha256(patch)
    if digest != PATCH_SHA256:
        problems.append(f"vendored plugin patch hash is {digest}, expected {PATCH_SHA256}")
    package = installed / "package.json"
    source = installed / "src/index.ts"
    if not package.is_file() or not source.is_file():
        return [*problems, f"Langfuse plugin {PLUGIN_VERSION} is not installed at {installed}"]
    version = json.loads(package.read_text()).get("version")
    if version != PLUGIN_VERSION:
        problems.append(f"installed Langfuse plugin is {version}, expected {PLUGIN_VERSION}")
    if not (orig / "src/index.ts").is_file():
        return [*problems, f"original plugin backup is missing: {orig}"]
    if problems:
        return problems
    expected = _expected_source(orig, patch)
    if source.read_text() != expected:
        problems.append("installed Langfuse plugin is not the patched 0.1.2 source")
    return problems


def apply_plugin(installed: Path | None = None, orig: Path | None = None, patch: Path | None = None) -> str:
    """Rewrite an unpatched 0.1.2 install from the vendored patch. Leave a patched tree alone."""
    installed = installed or INSTALLED_PLUGIN
    orig = orig or ORIG_PLUGIN
    patch = patch or PATCH_PATH
    if _sha256(patch) != PATCH_SHA256:
        raise RuntimeError("refusing to apply a plugin patch whose hash does not match the ticket")
    expected = _expected_source(orig, patch)
    source = installed / "src/index.ts"
    current = source.read_text() if source.is_file() else None
    if current == expected:
        return "already patched"
    original = (orig / "src/index.ts").read_text()
    if current != original:
        raise RuntimeError(f"{source} is neither the original 0.1.2 plugin nor the vendored patch")
    source.write_text(expected)
    return "patched"


def plugin_source() -> Path:
    return INSTALLED_PLUGIN / "src/index.ts"
