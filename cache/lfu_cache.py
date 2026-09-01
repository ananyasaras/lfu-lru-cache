"""
Thread-safe LFU (Least Frequently Used) cache, O(1) get/put.

Implementation follows the classic "frequency buckets" scheme:
  - key -> _Node (value, frequency)
  - frequency -> doubly linked list of nodes at that frequency (recency
    ordered within the bucket, so ties break LRU-within-LFU)
  - min_freq tracks the smallest non-empty frequency bucket for O(1) eviction

On a tie in frequency, the least-recently-used key within that frequency
is evicted (the standard LFU + LRU tiebreak).
"""
from __future__ import annotations

import threading
from collections import defaultdict
from typing import Any, Callable, Dict, Optional


class _Node:
    __slots__ = ("key", "value", "freq", "prev", "next")

    def __init__(self, key: Any = None, value: Any = None):
        self.key = key
        self.value = value
        self.freq = 1
        self.prev: Optional["_Node"] = None
        self.next: Optional["_Node"] = None


class _DoublyLinkedList:
    """A bucket of nodes sharing the same frequency, MRU at the head."""

    def __init__(self):
        self.head = _Node()
        self.tail = _Node()
        self.head.next = self.tail
        self.tail.prev = self.head
        self.size = 0

    def push_front(self, node: _Node) -> None:
        node.next = self.head.next
        node.prev = self.head
        self.head.next.prev = node
        self.head.next = node
        self.size += 1

    def remove(self, node: _Node) -> None:
        node.prev.next = node.next
        node.next.prev = node.prev
        self.size -= 1

    def pop_lru(self) -> _Node:
        lru = self.tail.prev
        self.remove(lru)
        return lru

    def is_empty(self) -> bool:
        return self.size == 0


class LFUCache:
    """Fixed-capacity cache that evicts the least-frequently-used item
    (ties broken by least-recently-used within that frequency).

    >>> c = LFUCache(capacity=2)
    >>> c.put("a", 1)
    >>> c.put("b", 2)
    >>> c.get("a")       # "a" now has freq 2, "b" still freq 1
    1
    >>> c.put("c", 3)    # evicts "b" (lowest freq)
    >>> c.get("b") is None
    True
    """

    def __init__(self, capacity: int, on_evict: Optional[Callable[[Any, Any], None]] = None):
        if capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self._on_evict = on_evict
        self._nodes: Dict[Any, _Node] = {}
        self._buckets: Dict[int, _DoublyLinkedList] = defaultdict(_DoublyLinkedList)
        self._min_freq = 0
        self._lock = threading.RLock()

    def _bump_freq(self, node: _Node) -> None:
        old_bucket = self._buckets[node.freq]
        old_bucket.remove(node)
        if old_bucket.is_empty() and self._min_freq == node.freq:
            self._min_freq += 1

        node.freq += 1
        self._buckets[node.freq].push_front(node)

    def get(self, key: Any) -> Optional[Any]:
        with self._lock:
            node = self._nodes.get(key)
            if node is None:
                return None
            self._bump_freq(node)
            return node.value

    def put(self, key: Any, value: Any) -> None:
        with self._lock:
            if self.capacity == 0:
                return

            if key in self._nodes:
                node = self._nodes[key]
                node.value = value
                self._bump_freq(node)
                return

            if len(self._nodes) >= self.capacity:
                lfu_bucket = self._buckets[self._min_freq]
                evicted = lfu_bucket.pop_lru()
                del self._nodes[evicted.key]
                if self._on_evict:
                    self._on_evict(evicted.key, evicted.value)

            node = _Node(key, value)
            self._nodes[key] = node
            self._buckets[1].push_front(node)
            self._min_freq = 1

    def delete(self, key: Any) -> bool:
        with self._lock:
            node = self._nodes.pop(key, None)
            if node is None:
                return False
            self._buckets[node.freq].remove(node)
            return True

    def frequency_of(self, key: Any) -> Optional[int]:
        with self._lock:
            node = self._nodes.get(key)
            return node.freq if node else None

    def __contains__(self, key: Any) -> bool:
        with self._lock:
            return key in self._nodes

    def __len__(self) -> int:
        with self._lock:
            return len(self._nodes)

    def clear(self) -> None:
        with self._lock:
            self._nodes.clear()
            self._buckets.clear()
            self._min_freq = 0
