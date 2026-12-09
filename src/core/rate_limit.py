import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, Request, status

from src.core.config import settings

# In-process fixed-window limiter keyed by client IP. Good enough for a
# single-process deployment; swap for Redis (or a proxy limiter) before
# scaling to multiple workers/replicas.
_hits: dict[str, deque[float]] = {}
_lock = Lock()


def _prune(bucket: deque[float], cutoff: float) -> None:
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()


def login_rate_limit(request: Request) -> None:
    now = time.monotonic()
    window = settings.login_rate_window_seconds
    limit = settings.login_rate_limit
    key = request.client.host if request.client else "unknown"

    with _lock:
        bucket = _hits.setdefault(key, deque())
        _prune(bucket, now - window)

        if len(bucket) >= limit:
            retry_after = max(1, int(bucket[0] + window - now) + 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts, please retry later",
                headers={"Retry-After": str(retry_after)},
            )

        bucket.append(now)

        # Guard against unbounded growth from many distinct clients.
        if len(_hits) > 10_000:
            cutoff = now - window
            for stale_key in [k for k, v in _hits.items() if not v or v[-1] <= cutoff]:
                _hits.pop(stale_key, None)
