import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, Request, status

from src.core.config import settings


class FixedWindowLimiter:
    """Thread-safe, per-client-IP fixed-window limiter.

    In-process only: adequate for a single-process deployment. Swap for Redis
    (or a proxy limiter) before scaling to multiple workers/replicas.
    """

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    @staticmethod
    def _prune(bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def __call__(self, request: Request) -> None:
        now = time.monotonic()
        window = settings.login_rate_window_seconds
        limit = settings.login_rate_limit
        key = request.client.host if request.client else "unknown"

        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            self._prune(bucket, now - window)

            if len(bucket) >= limit:
                retry_after = max(1, int(bucket[0] + window - now) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many attempts, please retry later",
                    headers={"Retry-After": str(retry_after)},
                )

            bucket.append(now)

            # Guard against unbounded growth from many distinct clients.
            if len(self._hits) > 10_000:
                cutoff = now - window
                for stale_key in [
                    k for k, v in self._hits.items() if not v or v[-1] <= cutoff
                ]:
                    self._hits.pop(stale_key, None)


# Separate buckets so an auth-flow burst cannot lock out password changes.
login_rate_limit = FixedWindowLimiter()
password_rate_limit = FixedWindowLimiter()
