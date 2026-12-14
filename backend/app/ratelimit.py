from __future__ import annotations
import threading
import time
from collections import deque
from typing import Deque, Dict, Tuple


class SlidingWindowLimiter:
    """Thread-safe in-process sliding-window counter (SEC-04).

    Demo-scale control only: state resets on restart and is per-process. It exists to stop
    trivial credential stuffing / brute-force loops, not to replace an edge WAF.
    """

    def __init__(self, *, limit: int, window_seconds: float, max_keys: int = 4096):
        self.limit = limit
        self.window = window_seconds
        self.max_keys = max_keys
        self._events: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> Tuple[bool, float]:
        """Record an attempt. Returns (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry = max(0.0, bucket[0] + self.window - now)
                return False, retry
            bucket.append(now)
            # bounded memory: drop empty stale buckets
            if len(self._events) > self.max_keys:
                for k in [k for k, v in self._events.items() if not v][: self.max_keys // 8]:
                    self._events.pop(k, None)
            return True, 0.0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


def _client_ip(request) -> str:
    # Prefer the actual socket peer; do not trust X-Forwarded-For without a trusted proxy.
    client = getattr(request, "client", None)
    return getattr(client, "host", "unknown") if client else "unknown"


def _client_key(request, email: str) -> str:
    return f"{_client_ip(request)}|{email}"
