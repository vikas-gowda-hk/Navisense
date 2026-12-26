"""Small in-memory sliding-window rate limiter.

It is per process. With several backend processes, move the counters to Redis.
"""
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.errors import AppError

_hits: dict[str, deque[float]] = defaultdict(deque)


def rate_limit(name: str, limit: int, window_s: int):
    def check(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        hits, now = _hits[f"{name}:{client}"], time.monotonic()
        while hits and now - hits[0] > window_s:
            hits.popleft()
        if len(hits) >= limit:
            raise AppError("rate_limited", "Too many attempts. Wait a minute and try again.", 429)
        hits.append(now)
    return check


def reset() -> None:
    _hits.clear()
