"""
K8s Certinator AI — Health Check Endpoints

Liveness and readiness probes for Kubernetes / Azure Container Apps.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

_READY_CHECK_TIMEOUT: float = 5.0


async def _check_llm_endpoint() -> tuple[bool, str]:
    """Probe the LLM endpoint with a lightweight HTTP request."""
    import config as _cfg

    if _cfg.LLM_PROVIDER == "local":
        return True, "provider=local (implicit)"

    endpoint = _cfg.LLM_ENDPOINT
    if not endpoint:
        return False, "LLM_ENDPOINT not configured"

    try:
        import httpx

        async with httpx.AsyncClient(timeout=_READY_CHECK_TIMEOUT) as client:
            resp = await client.head(endpoint)
            if resp.status_code < 500:
                return True, f"status={resp.status_code}"
            return False, f"status={resp.status_code}"
    except Exception as exc:
        return False, str(exc)


async def _check_k8s_docs() -> tuple[bool, str]:
    """Probe the Kubernetes documentation endpoint."""
    docs_url = "https://kubernetes.io"
    try:
        import httpx

        async with httpx.AsyncClient(timeout=_READY_CHECK_TIMEOUT) as client:
            resp = await client.head(docs_url)
            if resp.status_code < 500:
                return True, f"status={resp.status_code}"
            return False, f"status={resp.status_code}"
    except Exception as exc:
        return False, str(exc)


def _check_thread_store() -> tuple[bool, str]:
    """Check thread store availability."""
    from thread_store import get_thread_count

    try:
        count = get_thread_count()
        return True, f"threads={count}"
    except Exception as exc:
        return False, str(exc)


def register_health_endpoints(app) -> None:  # type: ignore[type-arg]
    """Register /health/live and /health/ready endpoints on a FastAPI app."""
    from fastapi.responses import JSONResponse

    @app.get("/health/live", tags=["health"])
    async def liveness() -> dict:
        """Always returns 200 — process is alive."""
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    async def readiness():
        """Returns 200 when all dependencies are reachable."""
        llm_ok, llm_detail = await _check_llm_endpoint()
        k8s_ok, k8s_detail = await _check_k8s_docs()
        store_ok, store_detail = _check_thread_store()

        checks = {
            "llm": {"ok": llm_ok, "detail": llm_detail},
            "k8s_docs": {"ok": k8s_ok, "detail": k8s_detail},
            "thread_store": {"ok": store_ok, "detail": store_detail},
        }
        all_ok = llm_ok and store_ok  # k8s_docs is non-critical
        return JSONResponse(
            content={"status": "ok" if all_ok else "degraded", "checks": checks},
            status_code=200 if all_ok else 503,
        )
