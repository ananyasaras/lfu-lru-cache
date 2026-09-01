"""
Thread-safe LRU (Least Recently Used) cache.

Implementation: hash map (key -> node) + intrusive doubly linked list
ordered by recency, giving O(1) get/put/evict. A single RLock makes every
public method atomic, so the cache is safe to share across threads.
"""
from __future__ import annotations

import threading
from typing import Any, Callable, Dict, Optional


class _Node:
    __slots__ = ("key", "value", "prev", "next")

    def __init__(self, key: Any = None, value: Any = None):
        self.key = key
        self.value = value
        self.prev: Optional["_Node"] = None
        self.next: Optional["_Node"] = None


class LRUCache:
    """Fixed-capacity cache that evicts the least-recently-used item.

    >>> c = LRUCache(capacity=2)
    >>> c.put("a", 1)
    >>> c.put("b", 2)
    >>> c.get("a")
    1
    >>> c.put("c", 3)   # evicts "b" (least recently used after the get above)
    >>> c.get("b") is None
    True
    """

    def __init__(self, capacity: int, on_evict: Optional[Callable[[Any, Any], None]] = None):
        if capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self._on_evict = on_evict
        self._map: Dict[Any, _Node] = {}
        self._lock = threading.RLock()

        # Sentinel head/tail simplify insert/remove at list boundaries.
        self._head = _Node()  # head.next = most recently used
        self._tail = _Node()  # tail.prev = least recently used
        self._head.next = self._tail
        self._tail.prev = self._head

    # -- internal list ops (caller must hold the lock) --------------------
    def _remove(self, node: _Node) -> None:
        node.prev.next = node.next
        node.next.prev = node.prev

    def _push_front(self, node: _Node) -> None:
        node.next = self._head.next
        node.prev = self._head
        self._head.next.prev = node
        self._head.next = node

    def _pop_lru(self) -> _Node:
        lru = self._tail.prev
        self._remove(lru)
        return lru

    # -- public API ---------------------------------------------------------
    def get(self, key: Any) -> Optional[Any]:
        with self._lock:
            node = self._map.get(key)
            if node is None:
                return None
            self._remove(node)
            self._push_front(node)
            return node.value

    def put(self, key: Any, value: Any) -> None:
        with self._lock:
            if key in self._map:
                node = self._map[key]
                node.value = value
                self._remove(node)
                self._push_front(node)
                return

            if len(self._map) >= self.capacity:
                evicted = self._pop_lru()
                del self._map[evicted.key]
                if self._on_evict:
                    self._on_evict(evicted.key, evicted.value)

            node = _Node(key, value)
            self._map[key] = node
            self._push_front(node)

    def delete(self, key: Any) -> bool:
        with self._lock:
            node = self._map.pop(key, None)
            if node is None:
                return False
            self._remove(node)
            return True

    def __contains__(self, key: Any) -> bool:
        with self._lock:
            return key in self._map

    def __len__(self) -> int:
        with self._lock:
            return len(self._map)

    def clear(self) -> None:
        with self._lock:
            self._map.clear()
            self._head.next = self._tail
            self._tail.prev = self._head

    def keys_by_recency(self) -> list:
        """Most-recently-used first. O(n) — for debugging/tests, not hot paths."""
        with self._lock:
            result = []
            node = self._head.next
            while node is not self._tail:
                result.append(node.key)
                node = node.next
            return result
