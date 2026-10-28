import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = [ROOT / "arena", ROOT / "packages" / "arena-pi" / "extensions"]
# Addons live outside the core; the core never imports or names them.
NAMES = re.compile(r"\b(addons|arena_[a-z_]+|langfuse|dashboard|viewer|legacy|replay|hybrids?)\b", re.IGNORECASE)
IMPORT = re.compile(r"^\s*(from\s+\S+\s+import|import\s|.*\bimport\(|.*\bfrom\s+[\"'])")


def offenders(roots: list[Path]) -> list[str]:
    found = []
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.suffix not in (".py", ".ts") or "node_modules" in path.parts:
                continue
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if IMPORT.match(line) and NAMES.search(line):
                    found.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    return found


class CoreBoundaryTests(unittest.TestCase):
    def test_the_core_imports_no_addon(self):
        self.assertEqual(offenders(CORE), [])

    def test_a_probe_import_is_caught(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "engine.py"
            probe.write_text("from arena_dashboard import viewer_data\n")
            global ROOT
            saved, ROOT = ROOT, Path(tmp)
            try:
                self.assertEqual(len(offenders([Path(tmp)])), 1)
            finally:
                ROOT = saved
