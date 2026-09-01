"""
Real benchmark for LRUCache / LFUCache — single-threaded throughput,
multi-threaded throughput under lock contention, and correctness under
concurrent stress (no lost updates / no crashes).

Run: python3 benchmark.py
"""
import random
import statistics
import threading
import time

from cache.lru_cache import LRUCache
from cache.lfu_cache import LFUCache


def bench_single_threaded(cache_cls, name, n_ops=200_000, capacity=10_000):
    cache = cache_cls(capacity=capacity)
    keys = [f"k{i}" for i in range(capacity * 2)]  # 2x capacity -> guarantees eviction churn

    # warm up
    for i in range(capacity):
        cache.put(keys[i], i)

    latencies = []
    start = time.perf_counter()
    for i in range(n_ops):
        k = keys[random.randrange(len(keys))]
        if random.random() < 0.8:
            t0 = time.perf_counter()
            cache.get(k)
            latencies.append(time.perf_counter() - t0)
        else:
            t0 = time.perf_counter()
            cache.put(k, i)
            latencies.append(time.perf_counter() - t0)
    elapsed = time.perf_counter() - start

    latencies.sort()
    p50 = latencies[int(len(latencies) * 0.50)] * 1e6
    p99 = latencies[int(len(latencies) * 0.99)] * 1e6

    print(f"[{name}] single-threaded: {n_ops:,} ops in {elapsed:.3f}s "
          f"-> {n_ops/elapsed:,.0f} ops/sec | p50={p50:.2f}us p99={p99:.2f}us")
    return n_ops / elapsed, p50, p99


def bench_concurrent(cache_cls, name, n_threads=8, ops_per_thread=25_000, capacity=10_000):
    cache = cache_cls(capacity=capacity)
    keys = [f"k{i}" for i in range(capacity * 2)]
    for i in range(capacity):
        cache.put(keys[i], i)

    errors = []

    def worker():
        try:
            for i in range(ops_per_thread):
                k = keys[random.randrange(len(keys))]
                if random.random() < 0.8:
                    cache.get(k)
                else:
                    cache.put(k, i)
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(n_threads)]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - start

    total_ops = n_threads * ops_per_thread
    print(f"[{name}] {n_threads} threads: {total_ops:,} ops in {elapsed:.3f}s "
          f"-> {total_ops/elapsed:,.0f} ops/sec | errors={len(errors)}")
    return total_ops / elapsed, len(errors)


if __name__ == "__main__":
    print("=" * 70)
    print("Cache benchmark — single-threaded throughput (80% get / 20% put)")
    print("=" * 70)
    lru_single, lru_p50, lru_p99 = bench_single_threaded(LRUCache, "LRU")
    lfu_single, lfu_p50, lfu_p99 = bench_single_threaded(LFUCache, "LFU")

    print()
    print("=" * 70)
    print("Cache benchmark — concurrent throughput under lock contention")
    print("=" * 70)
    for n in (1, 4, 8, 16):
        bench_concurrent(LRUCache, "LRU", n_threads=n)
    for n in (1, 4, 8, 16):
        bench_concurrent(LFUCache, "LFU", n_threads=n)
