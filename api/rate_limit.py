"""Thread-safe in-memory sliding-window rate limiter (SEC-03, AI-04, FX-02)."""

import math
import threading
import time
from collections import deque

from services import ServiceError


class SlidingWindowLimiter:
    """Tracks timestamps per key within a rolling window and returns Retry-After seconds."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str) -> int | None:
        """Record a hit for key if allowed; return Retry-After seconds if rate-limited."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, math.ceil(bucket[0] + self.window_seconds - now))
                return retry_after
            bucket.append(now)
            return None

    def enforce(self, key: str, message: str = "Rate limit exceeded") -> None:
        retry_after = self.check(key)
        if retry_after is not None:
            raise ServiceError(
                "RATE_LIMITED",
                message,
                headers={"Retry-After": str(retry_after)},
            )


# Shared per-user limiter across /search, /ai/recommend, and /ai/ask (AI-04).
ai_limiter = SlidingWindowLimiter(max_requests=10, window_seconds=60.0)

# Per-user limiter for creating lesson comments (FX-02).
comment_limiter = SlidingWindowLimiter(max_requests=5, window_seconds=60.0)
