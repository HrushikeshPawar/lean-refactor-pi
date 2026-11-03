"""Build runs/submission/code.zip from tracked files at HEAD and validate it.

Usage: uv run python scripts/build_code_zip.py
Mirrors the organizers' code.zip rules; exits 1 with offending paths on any failure.
"""
import hashlib
import io
import re
import stat
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "runs/submission/code.zip"
EXCLUDE = ("experiments/", "docs/history/")
EXCLUDE_RE = re.compile(r"^docs/PLAN-[^/]*\.md$")
SELF = "scripts/build_code_zip.py"
EXECUTABLE = {"scripts/setup.sh"}  # the README runs it as ./scripts/setup.sh
MAX_FILE = 50 * 1024 * 1024
SECRETS = re.compile(rb"sk-or-v1-|sk-[A-Za-z0-9]{20,}|ghp_|hf_[A-Za-z0-9]{30,}|AKIA|PRIVATE KEY")
PERSONAL = re.compile(rb"/mnt/SharedDrive|/home/hrushikesh|/run/media")


KEEP = ("experiments/strategy-bank/", "docs/PLAN-cards-deck.md")  # how the strategy cards were made; the README cites them


def excluded(name: str) -> bool:
    if name.startswith(KEEP):
        return False
    return name.startswith(EXCLUDE) or bool(EXCLUDE_RE.match(name))


def build() -> bytes:
    tar = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "--format=zip", "HEAD"], check=True, capture_output=True
    ).stdout
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(tar)) as src, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            if info.is_dir() or excluded(info.filename):
                continue
            info.create_system = 3  # unix permissions, so unzip restores them
            executable = info.filename in EXECUTABLE or (info.external_attr >> 16) & 0o111
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            dst.writestr(info, src.read(info), compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


def validate(data: bytes) -> list[str]:
    errors: list[str] = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        return [f"not a zip: {e}"]
    seen: set[str] = set()
    for info in zf.infolist():
        n = info.filename
        p = PurePosixPath(n)
        if n.startswith("/") or ".." in p.parts or "\\" in n or ":" in n:
            errors.append(f"unsafe path: {n}")
        if n in seen:
            errors.append(f"duplicate path: {n}")
        seen.add(n)
        if info.flag_bits & 0x1:
            errors.append(f"encrypted: {n}")
        mode = info.external_attr >> 16
        if stat.S_IFMT(mode) and not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            errors.append(f"symlink or special file: {n}")
        if info.is_dir():
            continue
        if info.file_size > MAX_FILE:
            errors.append(f"over 50 MB: {n}")
            continue
        if n == SELF:
            continue  # this script holds the patterns it scans for
        body = zf.read(info)
        for rx, label in ((SECRETS, "key pattern"), (PERSONAL, "personal path")):
            m = rx.search(body)
            if m:
                errors.append(f"{label} {m.group().decode(errors='replace')!r}: {n}")
    readmes = [n for n in seen if PurePosixPath(n).name == "README.md" and len(PurePosixPath(n).parts) <= 2]
    if not readmes:
        errors.append("no README.md at zip root or one directory deep")
    return errors


def main() -> int:
    data = build()
    errors = validate(data)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(data)
    n = len(zipfile.ZipFile(io.BytesIO(data)).infolist())
    print(f"{OUT}\nfiles {n}  size {len(data)} bytes  sha256 {hashlib.sha256(data).hexdigest()}")
    for e in errors:
        print("FAIL", e)
    print("zip check:", "FAILED" if errors else "ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
