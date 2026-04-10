"""
K8s Certinator AI — Configuration

Centralised configuration loaded from environment variables.
Supports Azure AI Foundry, GitHub Models, and FoundryLocal as LLM providers.
"""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from agent_framework.azure import AzureAIClient
    from agent_framework.openai import OpenAIChatClient

log = logging.getLogger(__name__)

# ── LLM Provider Selection ────────────────────────────────────────────────
LLM_PROVIDER: Literal["azure", "github", "local"] = os.getenv(
    "LLM_PROVIDER", "azure"
).lower()  # type: ignore[assignment]

# ── Shared Endpoint ───────────────────────────────────────────────────────
LLM_ENDPOINT: str = os.getenv(
    "LLM_ENDPOINT",
    "https://models.github.ai/inference" if LLM_PROVIDER == "github" else "",
)

# ── GitHub Models Configuration ───────────────────────────────────────────
GITHUB_TOKEN: str = os.getenv("GITHUB_TOKEN", "")

# ── Per-provider default model names ─────────────────────────────────────
_PROVIDER_DEFAULT_MODELS: dict[str, str] = {
    "azure": "gpt-4.1",
    "github": "openai/gpt-4o",
    "local": "qwen2.5-14b",
}

LLM_MODEL_DEFAULT: str = os.getenv(
    "LLM_MODEL_DEFAULT",
    _PROVIDER_DEFAULT_MODELS.get(LLM_PROVIDER, "gpt-4.1"),
)

# ── Per-agent model overrides ─────────────────────────────────────────────
LLM_MODEL_COORDINATOR: str = os.getenv("LLM_MODEL_COORDINATOR", LLM_MODEL_DEFAULT)
LLM_MODEL_CERT_INFO: str = os.getenv("LLM_MODEL_CERT_INFO", LLM_MODEL_DEFAULT)
LLM_MODEL_CRITIC: str = os.getenv("LLM_MODEL_CRITIC", LLM_MODEL_DEFAULT)
LLM_MODEL_LEARNING_PATH_FETCHER: str = os.getenv(
    "LLM_MODEL_LEARNING_PATH_FETCHER", LLM_MODEL_DEFAULT
)
LLM_MODEL_PRACTICE_QUESTIONS: str = os.getenv(
    "LLM_MODEL_PRACTICE_QUESTIONS", LLM_MODEL_DEFAULT
)
LLM_MODEL_STUDY_PLAN_GENERATOR: str = os.getenv(
    "LLM_MODEL_STUDY_PLAN_GENERATOR", LLM_MODEL_DEFAULT
)

# ── Rate Limiting ─────────────────────────────────────────────────────────
RATE_LIMIT_ENABLED: bool = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT_REQUESTS_PER_MINUTE: int = int(
    os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "20")
)
RATE_LIMIT_PER_SESSION: int = int(os.getenv("RATE_LIMIT_PER_SESSION", "20"))
RATE_LIMIT_PER_IP: int = int(os.getenv("RATE_LIMIT_PER_IP", "60"))

# ── Server ────────────────────────────────────────────────────────────────
AGUI_HOST: str = os.getenv("AGUI_HOST", "127.0.0.1")
AGUI_PORT: int = int(os.getenv("AGUI_PORT", "8000"))

# ── Practice Questions ────────────────────────────────────────────────────
DEFAULT_PRACTICE_QUESTIONS: int = int(os.getenv("DEFAULT_PRACTICE_QUESTIONS", "10"))

# ── Workflow Visualization ────────────────────────────────────────────────
GENERATE_WORKFLOW_VISUALIZATION: bool = (
    os.getenv("GENERATE_WORKFLOW_VISUALIZATION", "false").lower() == "true"
)

# ── Kubernetes MCP ────────────────────────────────────────────────────────
# Context7 MCP provides Kubernetes documentation from kubernetes.io
CONTEXT7_API_KEY: str = os.getenv("CONTEXT7_API_KEY", "")
if not CONTEXT7_API_KEY:
    log.warning(
        "CONTEXT7_API_KEY is not set. The Kubernetes Docs MCP tool will connect "
        "unauthenticated, which may result in rate limiting or access errors. "
        "Set CONTEXT7_API_KEY in your .env file."
    )

# ── Supported Kubernetes Certifications ───────────────────────────────────
K8S_CERTIFICATIONS = ["CKA", "CKAD", "CKS"]


def get_ai_client(
    model_deployment_name: str,
    project_endpoint: str | None = None,
    credential: Any | None = None,
) -> "AzureAIClient | OpenAIChatClient":
    """
    Create an AI client based on the configured LLM provider.

    Parameters:
        model_deployment_name: Model deployment name or model ID.
        project_endpoint: Azure AI Foundry project endpoint (azure only).
        credential: Azure credential object (azure only).

    Returns:
        AzureAIClient for azure, OpenAIChatClient for github/local.
    """
    if LLM_PROVIDER == "azure":
        from agent_framework.azure import AzureAIClient

        endpoint = project_endpoint or LLM_ENDPOINT
        if not endpoint:
            raise ValueError(
                "LLM_ENDPOINT must be set when LLM_PROVIDER=azure. "
                "Set it to your Azure AI Foundry project endpoint."
            )
        return AzureAIClient(
            project_endpoint=endpoint,
            model_deployment_name=model_deployment_name,
            credential=credential,
        )

    if LLM_PROVIDER == "github":
        from agent_framework.openai import OpenAIChatClient

        token = GITHUB_TOKEN
        if not token:
            raise ValueError(
                "GITHUB_TOKEN must be set when LLM_PROVIDER=github."
            )
        return OpenAIChatClient(
            endpoint=LLM_ENDPOINT or "https://models.github.ai/inference",
            model=model_deployment_name,
            api_key=token,
        )

    if LLM_PROVIDER == "local":
        try:
            from foundry_local import FoundryLocalManager

            manager = FoundryLocalManager(model_deployment_name)
            endpoint = manager.endpoint
            api_key = manager.api_key
        except Exception as exc:
            raise RuntimeError(
                "FoundryLocal is not running or the model is not available. "
                f"Run 'foundry model run {model_deployment_name}' first. "
                f"Original error: {exc}"
            ) from exc

        from agent_framework.openai import OpenAIChatClient

        return OpenAIChatClient(
            endpoint=endpoint,
            model=model_deployment_name,
            api_key=api_key,
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER: {LLM_PROVIDER!r}. "
        "Choose one of: azure, github, local."
    )
