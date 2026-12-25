from collections import defaultdict, deque
import ipaddress
import threading
import time
from typing import Deque, Dict, Optional

from fastapi import HTTPException, Request, status

import config


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and bucket."""

    _PRUNE_INTERVAL = 256

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._ops = 0

    def _prune_stale_locked(self, cutoff: float) -> None:
        stale_keys = []
        for k, dq in self._hits.items():
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if not dq:
                stale_keys.append(k)
        for k in stale_keys:
            del self._hits[k]

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            self._ops += 1
            if self._ops % self._PRUNE_INTERVAL == 0:
                self._prune_stale_locked(cutoff)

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
            self._ops = 0


rate_limiter = SlidingWindowRateLimiter()


def _parse_valid_ip(candidate: str) -> Optional[str]:
    stripped = candidate.strip()
    if not stripped:
        return None
    try:
        return str(ipaddress.ip_address(stripped))
    except ValueError:
        return None


def _client_ip(request: Request) -> str:
    if config.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            first_ip = _parse_valid_ip(forwarded_for.split(",", 1)[0])
            if first_ip:
                return first_ip
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            parsed_real = _parse_valid_ip(real_ip)
            if parsed_real:
                return parsed_real

    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def enforce_general_rate_limit(request: Request) -> None:
    ip = _client_ip(request)
    rate_limiter.check(f"general:{ip}", config.RATE_LIMIT_REQUESTS, config.RATE_LIMIT_WINDOW_SECONDS)


def enforce_analyze_rate_limit(request: Request) -> None:
    ip = _client_ip(request)
    rate_limiter.check(f"analyze:{ip}", config.ANALYZE_RATE_LIMIT_REQUESTS, config.RATE_LIMIT_WINDOW_SECONDS)
