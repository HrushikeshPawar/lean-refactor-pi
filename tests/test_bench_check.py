from arena.cli import bench_check

GOOD = {"name": "a", "source": "s", "statement": "theorem a", "proof_length": 5, "version_info": [{"v1": "c1"}]}


def run(rows, heartbeats=("a", "b"), known=(("s", "v1", "c1"),), tmp_path=None):
    return bench_check.check(rows, set(heartbeats), set(known), tmp_path / "ws", 100 * 1024**3)


def test_clean_rows_pass(tmp_path):
    lines, ok = run([GOOD], tmp_path=tmp_path)
    assert ok and lines[-1].startswith("GO:")


def test_row_without_heartbeat_fails(tmp_path):
    lines, ok = run([GOOD], heartbeats=("b",), tmp_path=tmp_path)
    assert not ok and "no heartbeat denominator" in lines[0]


def test_duplicate_name_flagged(tmp_path):
    lines, ok = run([GOOD, dict(GOOD)], tmp_path=tmp_path)
    assert not ok and "duplicate name" in lines[1]


def test_missing_statement_and_length_keys(tmp_path):
    row = {"name": "a", "source": "s", "version_info": [{"v1": "c1"}]}
    lines, ok = run([row], tmp_path=tmp_path)
    assert not ok and "no statement" in lines[0] and "proof_length not positive" in lines[0]


def test_new_version_missing_from_tsv_with_disk(tmp_path):
    existing = tmp_path / "ws" / "s-v1"
    existing.mkdir(parents=True)
    (existing / "f").write_bytes(b"x" * 1024)
    row = dict(GOOD, version_info=[{"v1": "c1"}, {"v2": "c2"}])
    lines, ok = run([row], tmp_path=tmp_path)
    assert not ok
    assert any("v2" in line and "measured s-v1" in line for line in lines)
    assert lines[-1].startswith("NO-GO")


def test_reference_names_use_the_scoring_lookup(monkeypatch):
    def reference(name):
        if name != "a":
            raise ValueError("Published reference denominators are unavailable")
        return 10, 20

    monkeypatch.setattr(bench_check.scoring, "reference", reference)
    assert bench_check.reference_names([{"name": "a"}, {"name": "b"}]) == {"a"}
