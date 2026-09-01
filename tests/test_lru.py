import threading

import pytest

from cache.lru_cache import LRUCache


def test_basic_get_put():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    assert c.get("a") == 1
    assert c.get("b") == 2
    assert c.get("missing") is None


def test_eviction_order():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.get("a")          # "a" now most recently used
    c.put("c", 3)        # should evict "b", the LRU item
    assert c.get("b") is None
    assert c.get("a") == 1
    assert c.get("c") == 3


def test_put_existing_key_updates_value_and_recency():
    c = LRUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.put("a", 100)      # updates value, bumps recency
    c.put("c", 3)          # should evict "b", not "a"
    assert c.get("a") == 100
    assert c.get("b") is None
    assert c.get("c") == 3


def test_capacity_must_be_positive():
    with pytest.raises(ValueError):
        LRUCache(0)


def test_delete():
    c = LRUCache(2)
    c.put("a", 1)
    assert c.delete("a") is True
    assert c.get("a") is None
    assert c.delete("a") is False


def test_on_evict_callback_fires():
    evicted = []
    c = LRUCache(1, on_evict=lambda k, v: evicted.append((k, v)))
    c.put("a", 1)
    c.put("b", 2)
    assert evicted == [("a", 1)]


def test_len_and_contains():
    c = LRUCache(3)
    c.put("a", 1)
    c.put("b", 2)
    assert len(c) == 2
    assert "a" in c
    assert "z" not in c


def test_clear():
    c = LRUCache(2)
    c.put("a", 1)
    c.clear()
    assert len(c) == 0
    assert c.get("a") is None


def test_keys_by_recency_order():
    c = LRUCache(3)
    c.put("a", 1)
    c.put("b", 2)
    c.put("c", 3)
    c.get("a")
    assert c.keys_by_recency() == ["a", "c", "b"]


def test_thread_safety_no_crash_under_concurrent_access():
    c = LRUCache(50)

    def worker(offset):
        for i in range(500):
            key = f"k{(i + offset) % 100}"
            c.put(key, i)
            c.get(key)

    threads = [threading.Thread(target=worker, args=(t * 17,)) for t in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # No assertion on exact contents (concurrent access order isn't
    # deterministic) — the test's purpose is to catch crashes/corruption
    # (e.g. linked-list pointers left in a broken state) under contention.
    assert len(c) <= 50
