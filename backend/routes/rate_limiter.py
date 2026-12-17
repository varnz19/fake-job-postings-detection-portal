from collections import defaultdict, deque
import threading
import time
from typing import Deque, Dict

from fastapi import HTTPException, Request, status

from config import (
    ANALYZE_RATE_LIMIT_REQUESTS,
    RATE_LIMIT_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
)


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and bucket."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= max_requests:
                retry_after = max(1, int(round(dq[0] + window_seconds - now)))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Please wait {retry_after} seconds before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )

            dq.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def _client_ip(request: Request) -> str:
    # Use direct socket client address by default to prevent spoofed X-Forwarded-For bypass
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def enforce_general_rate_limit(request: Request) -> None:
    ip = _client_ip(request)
    rate_limiter.check(f"general:{ip}", RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)


def enforce_analyze_rate_limit(request: Request) -> None:
    ip = _client_ip(request)
    rate_limiter.check(f"analyze:{ip}", ANALYZE_RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)
