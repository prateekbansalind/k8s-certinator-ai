"""
K8s Certinator AI — Executor helpers

Shared utilities used by all executor modules.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

_AUTH_MARKERS: tuple[str, ...] = (
    "defaultazurecredential failed",
    "clientauthenticationerror",
    "please run 'az login'",
    "authentication unavailable",
    "no accounts were found in the cache",
    "credentialunavailableerror",
    "httpresponseerror",
    "status: 401",
    "status: 403",
)


def is_azure_auth_error(exc: BaseException) -> bool:
    """Return True when *exc* is an Azure credential / authentication failure."""
    exc_class_name = type(exc).__name__
    if exc_class_name in {
        "ClientAuthenticationError",
        "CredentialUnavailableError",
        "HttpResponseError",
    }:
        return True

    current: BaseException | None = exc
    while current is not None:
        msg = str(current).lower()
        if any(marker in msg for marker in _AUTH_MARKERS):
            return True
        current = current.__cause__ or current.__context__
        if current is exc:
            break
    return False


_AZURE_AUTH_USER_MESSAGE: str = (
    "⚠️ **Azure authentication failed.** "
    "The app cannot connect to Azure AI Foundry because no valid credentials "
    "were found.\n\n"
    "**To fix this**, open a terminal and run:\n\n"
    "```\naz login\n```\n\n"
    "Then restart the application."
)


def get_user_friendly_error(exc: BaseException, fallback: str = "") -> str:
    """Return a user-friendly error message for common failure modes."""
    if is_azure_auth_error(exc):
        return _AZURE_AUTH_USER_MESSAGE

    from tools.mcp import is_mcp_error

    if isinstance(exc, Exception) and is_mcp_error(exc):
        return (
            "⚠️ **Kubernetes documentation is temporarily unavailable.** "
            "I could not reach the documentation source. "
            "Please try again in a moment."
        )

    return fallback or (
        "⚠️ **An unexpected error occurred.** "
        "Please try again. If the problem persists, check the server logs."
    )


def extract_response_text(response: Any) -> str:
    """Extract plain text from an agent response object."""
    if response is None:
        return ""
    if isinstance(response, str):
        return response

    # Check for .value on structured responses
    value = getattr(response, "value", None)
    if value is not None:
        if isinstance(value, str):
            return value

    # Iterate over contents
    contents = getattr(response, "contents", None) or []
    parts: list[str] = []
    for content in contents:
        text = getattr(content, "text", None)
        if isinstance(text, str) and text.strip():
            parts.append(text)
    if parts:
        return "".join(parts)

    return str(response)


def is_affirmative_reply(text: str) -> bool:
    """Return True when text expresses agreement/affirmation."""
    import re

    patterns = [
        r"\byes\b",
        r"\byep\b",
        r"\byeah\b",
        r"\bsure\b",
        r"\bplease\b",
        r"\bgo ahead\b",
        r"\bdo it\b",
        r"\bstart\b",
        r"\bcreate\b",
        r"\bgenerate\b",
        r"\bof course\b",
        r"\bdefinitely\b",
        r"\babsolutely\b",
        r"\bwhy not\b",
    ]
    lower = text.lower()
    return any(re.search(p, lower) for p in patterns)


# Re-export helpers from sub-modules so existing imports work
from executors.events import (  # noqa: E402
    emit_response,
    emit_response_streamed,
    emit_state_snapshot,
    stream_and_accumulate,
    update_workflow_progress,
)
from executors.retry import safe_agent_run, safe_agent_run_stream  # noqa: E402

__all__ = [
    "is_azure_auth_error",
    "get_user_friendly_error",
    "extract_response_text",
    "is_affirmative_reply",
    "emit_response",
    "emit_response_streamed",
    "emit_state_snapshot",
    "stream_and_accumulate",
    "update_workflow_progress",
    "safe_agent_run",
    "safe_agent_run_stream",
]
