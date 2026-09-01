import threading

import pytest

from cache.lfu_cache import LFUCache


def test_basic_get_put():
    c = LFUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    assert c.get("a") == 1
    assert c.get("b") == 2
    assert c.get("missing") is None


def test_evicts_least_frequently_used():
    c = LFUCache(2)
    c.put("a", 1)
    c.put("b", 2)
    c.get("a")           # a: freq 2, b: freq 1
    c.put("c", 3)         # evicts b (lowest freq)
    assert c.get("b") is None
    assert c.get("a") == 1
    assert c.get("c") == 3


def test_tie_breaks_by_least_recently_used():
    c = LFUCache(2)
    c.put("a", 1)
    c.put("b", 2)          # both at freq 1
    c.get("a")               # a: freq 2
    c.get("b")                 # b: freq 2, both tied again but b more recent
    c.put("c", 3)                # a and b both freq 2 -> evict LRU among them (a)
    assert c.get("a") is None
    assert c.get("b") == 2
    assert c.get("c") == 3


def test_put_existing_key_bumps_frequency():
    c = LFUCache(2)
    c.put("a", 1)
    c.put("a", 100)       # update counts as an access
    assert c.frequency_of("a") == 2
    assert c.get("a") == 100


def test_capacity_zero_never_stores_anything():
    c = LFUCache(1)
    c.capacity = 0        # simulate zero-capacity edge case directly
    c.put("a", 1)
    assert len(c) == 0


def test_capacity_must_be_positive():
    with pytest.raises(ValueError):
        LFUCache(0)


def test_delete():
    c = LFUCache(2)
    c.put("a", 1)
    assert c.delete("a") is True
    assert c.get("a") is None
    assert c.delete("a") is False


def test_on_evict_callback_fires():
    evicted = []
    c = LFUCache(1, on_evict=lambda k, v: evicted.append((k, v)))
    c.put("a", 1)
    c.put("b", 2)
    assert evicted == [("a", 1)]


def test_frequency_tracking():
    c = LFUCache(3)
    c.put("a", 1)
    c.get("a")
    c.get("a")
    assert c.frequency_of("a") == 3   # 1 put + 2 gets
    assert c.frequency_of("missing") is None


def test_thread_safety_no_crash_under_concurrent_access():
    c = LFUCache(50)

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

    assert len(c) <= 50
