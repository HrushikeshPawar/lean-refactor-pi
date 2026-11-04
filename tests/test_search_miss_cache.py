from arena import campaign, reply, tools


def test_search_miss_cache_is_keyed_by_index(tmp_path, monkeypatch):
    monkeypatch.setattr(campaign, "run_dir", lambda run_id: tmp_path)
    reply.remember_search_misses("r", {"q": {"hits": []}}, "idx-a")
    assert reply.cached_search_misses("r", "idx-a") == {"q": {"hits": []}}
    assert reply.cached_search_misses("r", "idx-b") == {}


def test_dotted_suffix_hit_counts_as_found():
    assert tools._is_name_hit({"why": "suffix"})
    assert not tools._is_name_hit({"why": "substring"})
