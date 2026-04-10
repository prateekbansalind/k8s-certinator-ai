"""
K8s Certinator AI — Transient-Error Retry Utilities
"""

import logging
from collections.abc import AsyncIterable
from typing import Any

from agent_framework import AgentRunResponseUpdate
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

MAX_RETRY_ATTEMPTS = 5

_TRANSIENT_TYPES: tuple[type[BaseException], ...] = (
    TimeoutError,
    OSError,
    ConnectionError,
)

try:
    import httpx
    _TRANSIENT_TYPES = _TRANSIENT_TYPES + (httpx.TimeoutException,)
except ImportError:
    pass

try:
    import openai
    _TRANSIENT_TYPES = _TRANSIENT_TYPES + (
        openai.RateLimitError,
        openai.APITimeoutError,
        openai.APIConnectionError,
    )
except ImportError:
    pass

try:
    from agent_framework.exceptions import ServiceResponseException
    _HAS_SERVICE_RESPONSE_EXCEPTION = True
except ImportError:
    _HAS_SERVICE_RESPONSE_EXCEPTION = False


def _is_transient_error(exc: BaseException) -> bool:
    """Return True when *exc* is a transient network/timeout/rate-limit failure."""
    if isinstance(exc, _TRANSIENT_TYPES):
        return True

    if _HAS_SERVICE_RESPONSE_EXCEPTION:
        from agent_framework.exceptions import ServiceResponseException
        if isinstance(exc, ServiceResponseException):
            status = getattr(exc, "status_code", None)
            if status in (429, 503, 502, 504):
                return True

    msg = str(exc).lower()
    return "rate limit" in msg or "429" in msg or "too many requests" in msg


async def safe_agent_run(agent: Any, messages: Any, **kwargs: Any) -> Any:
    """Run an agent with exponential-backoff retry for transient errors."""
    async for attempt in AsyncRetrying(
        retry=retry_if_exception(_is_transient_error),
        stop=stop_after_attempt(MAX_RETRY_ATTEMPTS),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    ):
        with attempt:
            return await agent.run(messages, **kwargs)


async def safe_agent_run_stream(
    agent: Any,
    messages: Any,
    **kwargs: Any,
) -> AsyncIterable[AgentRunResponseUpdate]:
    """Run an agent in streaming mode with retry for transient errors."""
    last_exc: BaseException | None = None
    for attempt_num in range(MAX_RETRY_ATTEMPTS):
        try:
            async for update in agent.run_stream(messages, **kwargs):
                yield update
            return
        except Exception as exc:
            if not _is_transient_error(exc):
                raise
            last_exc = exc
            import asyncio
            wait = min(2 ** attempt_num * 2, 30)
            logger.warning(
                "Transient error on stream attempt %d/%d, retrying in %ds: %s",
                attempt_num + 1,
                MAX_RETRY_ATTEMPTS,
                wait,
                exc,
            )
            await asyncio.sleep(wait)

    if last_exc is not None:
        raise last_exc
