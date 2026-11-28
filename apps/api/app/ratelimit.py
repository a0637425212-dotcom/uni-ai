"""Sliding-window rate limiter.

In-process and single-instance by design for Phase 1. Running more than one API
instance needs a shared store (Redis); the interface stays the same.
"""

import time
from collections import defaultdict, deque

from fastapi import Request

from app.errors import ApiError


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: float = 60.0) -> None:
        now = time.monotonic()
        q = self._hits[key]
        while q and q[0] <= now - window_seconds:
            q.popleft()
        if len(q) >= limit:
            retry = max(1, int(window_seconds - (now - q[0])))
            raise ApiError(429, "rate_limited", "Too many requests. Try again shortly.", {"Retry-After": str(retry)})
        q.append(now)

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    # Behind a proxy, configure uvicorn --proxy-headers / --forwarded-allow-ips so
    # request.client reflects the real client. We never trust X-Forwarded-For directly.
    return request.client.host if request.client else "unknown"
