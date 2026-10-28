import os
import tempfile

# Runs, caches and evaluations go to a temp root so tests never write into the repo's runs/ folder.
os.environ.setdefault("ARENA_RUNS_ROOT", tempfile.mkdtemp(prefix="arena-test-runs-"))
