"""Per-process cache and rate limiter for the assistant.

Both are deliberately in-memory: no Redis, no cron, no background jobs (the
brief forbids schedulers, and the demo runs one API process). The backend may
add its own limiter; this one keeps the AI lane safe on its own.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque
from typing import Any, Callable, Deque, Dict, Optional, Tuple

from .models import AskResult


class TTLCache:
    """Small LRU + TTL cache keyed by a caller-built digest."""

    def __init__(self, max_entries: int = 64, ttl_seconds: float = 300.0, clock: Callable[[], float] = time.monotonic) -> None:
        self._data: "OrderedDict[str, Tuple[float, AskResult]]" = OrderedDict()
        self._max = max(1, int(max_entries))
        self._ttl = float(ttl_seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[AskResult]:
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self.misses += 1
                return None
            stored_at, result = entry
            if self._clock() - stored_at > self._ttl:
                self._data.pop(key, None)
                self.misses += 1
                return None
            self._data.move_to_end(key)
            self.hits += 1
            return result

    def set(self, key: str, result: AskResult) -> None:
        with self._lock:
            self._data[key] = (self._clock(), result)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {"entries": len(self._data), "hits": self.hits, "misses": self.misses, "ttl_s": self._ttl}


class SlidingWindowLimiter:
    """Per-user request limiter (default 10/min, matching ARCHITECTURE section 5).

    Returns `retry_after` instead of blocking, so the caller can answer with a
    labelled fallback rather than a spinner.
    """

    def __init__(self, limit: int = 10, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:
        self._limit = max(1, int(limit))
        self._window = float(window_seconds)
        self._clock = clock
        self._events: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, user_id: str) -> Tuple[bool, float]:
        now = self._clock()
        with self._lock:
            bucket = self._events.setdefault(user_id, deque())
            while bucket and now - bucket[0] > self._window:
                bucket.popleft()
            if len(bucket) >= self._limit:
                retry_after = max(0.0, self._window - (now - bucket[0]))
                return False, round(retry_after, 1)
            bucket.append(now)
            if len(self._events) > 256:  # demo-scale guard against unbounded keys
                for key in [k for k, v in self._events.items() if not v][:64]:
                    self._events.pop(key, None)
            return True, 0.0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
