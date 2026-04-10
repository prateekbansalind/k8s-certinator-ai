"""
K8s Certinator AI — Rate Limiting Middleware

Custom FastAPI middleware that enforces per-IP and per-session
(thread_id) sliding-window rate limits.  Returns HTTP 429 with a
human-readable message and ``Retry-After`` header when limits are exceeded.

Configuration (env vars — see ``config.py``):
    RATE_LIMIT_ENABLED       — toggle on/off (default: true)
    RATE_LIMIT_PER_SESSION   — requests/min per thread_id (default: 20)
    RATE_LIMIT_PER_IP        — requests/min per IP (default: 60)
"""

from __future__ import annotations

import json
import logging
import time
from collections import defaultdict

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger(__name__)

_EXEMPT_PATHS: frozenset[str] = frozenset({"/health/live", "/health/ready"})
_WINDOW_SECONDS: float = 60.0


class _SlidingWindowCounter:
    def __init__(self) -> None:
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def hit(self, key: str, now: float | None = None) -> int:
        if now is None:
            now = time.monotonic()
        bucket = self._buckets[key]
        cutoff = now - _WINDOW_SECONDS
        self._buckets[key] = [t for t in bucket if t > cutoff]
        self._buckets[key].append(now)
        return len(self._buckets[key])

    def seconds_until_available(self, key: str, now: float | None = None) -> int:
        if now is None:
            now = time.monotonic()
        bucket = self._buckets.get(key, [])
        if not bucket:
            return 1
        oldest_in_window = min(bucket)
        remaining = _WINDOW_SECONDS - (now - oldest_in_window)
        return max(1, int(remaining) + 1)

    def reset(self) -> None:
        self._buckets.clear()


ip_counter = _SlidingWindowCounter()
session_counter = _SlidingWindowCounter()


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


async def _extract_thread_id(request: Request) -> str | None:
    try:
        body = await request.body()
        if not body:
            return None
        data = json.loads(body)
        return data.get("threadId") or data.get("thread_id")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def _build_429_response(limit_type: str, retry_after: int) -> JSONResponse:
    if limit_type == "session":
        detail = (
            "You've sent too many requests in this session. "
            "Please wait a moment before trying again."
        )
    else:
        detail = (
            "Too many requests from your IP address. "
            "Please wait a moment before trying again."
        )
    return JSONResponse(
        status_code=429,
        content={
            "error": "rate_limit_exceeded",
            "detail": detail,
            "retry_after": retry_after,
        },
        headers={"Retry-After": str(retry_after)},
    )


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """Starlette middleware enforcing per-IP and per-session rate limits."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        from config import RATE_LIMIT_ENABLED, RATE_LIMIT_PER_IP, RATE_LIMIT_PER_SESSION

        if not RATE_LIMIT_ENABLED:
            return await call_next(request)

        if request.url.path in _EXEMPT_PATHS:
            return await call_next(request)

        client_ip = _extract_client_ip(request)
        now = time.monotonic()

        ip_count = ip_counter.hit(client_ip, now)
        if ip_count > RATE_LIMIT_PER_IP:
            retry_after = ip_counter.seconds_until_available(client_ip, now)
            logger.warning(
                "Rate limit exceeded (IP): ip=%s count=%d limit=%d",
                client_ip, ip_count, RATE_LIMIT_PER_IP,
            )
            _record_rejection("ip", client_ip)
            return _build_429_response("ip", retry_after)

        thread_id = await _extract_thread_id(request)
        if thread_id:
            session_count = session_counter.hit(thread_id, now)
            if session_count > RATE_LIMIT_PER_SESSION:
                retry_after = session_counter.seconds_until_available(thread_id, now)
                logger.warning(
                    "Rate limit exceeded (session): thread_id=%s count=%d limit=%d",
                    thread_id, session_count, RATE_LIMIT_PER_SESSION,
                )
                _record_rejection("session", client_ip)
                return _build_429_response("session", retry_after)

        return await call_next(request)


def _record_rejection(limit_type: str, client_ip: str) -> None:
    try:
        from metrics import rate_limit_rejections
        rate_limit_rejections.add(1, {"limit_type": limit_type, "client_ip": client_ip})
    except Exception:
        pass
