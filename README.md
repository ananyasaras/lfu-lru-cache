# LRU / LFU Cache Library

Thread-safe, O(1) LRU and LFU cache implementations in pure Python — no
dependencies. Built to demonstrate the data structures interviewers
actually ask about (hash map + doubly linked list, frequency buckets) and
the concurrency handling real systems need around them.

[![CI](https://github.com/ananyasaras/lfu-lru-cache/actions/workflows/ci.yml/badge.svg)](https://github.com/ananyasaras/lfu-lru-cache/actions/workflows/ci.yml)
## Why both, and why they're different problems

- **LRU** needs O(1) access to "the most/least recently touched item."
  A hash map (key → node) + one doubly linked list ordered by recency
  gets you there: every `get`/`put` moves a node to the front in O(1),
  and eviction just pops the tail.
- **LFU** needs O(1) access to "the least *frequently* touched item,"
  which a single linked list can't give you — frequency isn't a total
  order you can maintain with one pointer move. The standard trick is a
  hash map of **frequency → doubly linked list of keys at that
  frequency**, plus a `min_freq` counter. Incrementing a key's frequency
  is: remove from its current bucket, append to `freq+1`'s bucket, update
  `min_freq` if the old bucket emptied out. Eviction pops from the
  `min_freq` bucket's tail (which also gives you the standard LFU+LRU
  tiebreak for free, since each bucket is itself LRU-ordered).

Both are O(1) for `get`, `put`, and eviction — no scans, no sorting.

## Concurrency

Every public method acquires a single `threading.RLock` for the duration
of the call, so both caches are safe to share across threads without
external locking. The lock is coarse-grained (one lock per cache, not
per-bucket) — that's a deliberate simplicity/throughput tradeoff worth
being able to explain: it avoids lock-ordering bugs between the map and
the linked list at the cost of serializing all access under heavy
contention. A striped or lock-free version would be the natural next
optimization if profiling showed contention.

## Usage

```python
from cache import LRUCache, LFUCache

lru = LRUCache(capacity=1000)
lru.put("user:42", {"name": "Ananya"})
lru.get("user:42")

lfu = LFUCache(capacity=1000, on_evict=lambda k, v: print(f"evicted {k}"))
lfu.put("session:abc", "...")
```

Both support `get`, `put`, `delete`, `__contains__`, `__len__`, `clear`,
and an optional `on_evict(key, value)` callback for hooking eviction
(e.g. writing evicted entries to a slower backing store).

## Running tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

20 tests covering correctness (eviction order, tie-breaking, updates),
edge cases (zero/negative capacity, repeated deletes), callback behavior,
and concurrent-access stress tests that hammer the cache from 8 threads
to catch corruption under contention.

## Benchmarks

Run `python3 benchmark.py` to reproduce. Measured on a single core:

| Workload | LRU | LFU |
|---|---|---|
| Single-threaded (200K ops, 80% get / 20% put) | 843,709 ops/sec, p50=0.54µs, p99=1.65µs | 801,888 ops/sec, p50=0.74µs, p99=1.65µs |
| 16 concurrent threads (400K ops) | 920,809 ops/sec, 0 errors | 742,852 ops/sec, 0 errors |

The coarse-grained lock (see "Concurrency" above) still sustains 900K+
ops/sec under 16-way contention with zero corruption — the tradeoff
described above holds up under actual load, not just in theory.

## Complexity

| Operation | LRU | LFU |
|---|---|---|
| `get` | O(1) | O(1) |
| `put` | O(1) | O(1) |
| `delete` | O(1) | O(1) |
| Space | O(capacity) | O(capacity) |
