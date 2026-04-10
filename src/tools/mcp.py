"""K8s Certinator AI — MCP tool builders for agent configuration."""

from __future__ import annotations

from agent_framework import MCPStreamableHTTPTool

from config import CONTEXT7_API_KEY

# Context7 MCP server provides documentation for open-source libraries
# including Kubernetes — documentation sourced from kubernetes.io
CONTEXT7_MCP_URL = "https://mcp.context7.com/mcp"


def create_k8s_docs_mcp_tool() -> MCPStreamableHTTPTool:
    """Build the Kubernetes documentation MCP tool (Context7)."""
    headers: dict[str, str] = {}
    if CONTEXT7_API_KEY:
        headers["Authorization"] = f"Bearer {CONTEXT7_API_KEY}"
    return MCPStreamableHTTPTool(
        name="Kubernetes Docs MCP",
        url=CONTEXT7_MCP_URL,
        approval_mode="never_require",
        headers=headers if headers else None,
        load_prompts=False,  # Context7 does not implement prompts/list
    )


def is_mcp_error(exc: Exception) -> bool:
    """Return True when *exc* indicates an MCP connectivity failure."""
    if isinstance(exc, (TimeoutError, OSError, ConnectionError)):
        return True

    try:
        import httpx

        if isinstance(
            exc,
            (
                httpx.TimeoutException,
                httpx.ConnectError,
                httpx.RemoteProtocolError,
            ),
        ):
            return True

        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500:
            return True
    except ImportError:
        pass

    msg = str(exc).lower()
    return "mcp.context7.com" in msg or "kubernetes.io" in msg or "/mcp" in msg
