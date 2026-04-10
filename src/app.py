"""
K8s Certinator AI — Main Entrypoint

Multi-agent system for Kubernetes certification exam preparation
(CKA, CKAD, CKS).  Runs as an HTTP server for use with AI Toolkit
Agent Inspector, or in CLI mode for quick testing.

Usage:
    # HTTP server mode (default)
    python src/app.py

    # CLI mode (interactive terminal)
    python src/app.py --cli
"""

import asyncio
import logging

from agent_framework.observability import configure_otel_providers
from agent_framework_ag_ui import AgentFrameworkAgent
from agent_framework_ag_ui._orchestrators import HumanInTheLoopOrchestrator
from dotenv import load_dotenv

from health import register_health_endpoints
from orchestrators import PersistentDefaultOrchestrator, RequestInfoOrchestrator
from state_schema import build_predict_state_config, build_state_schema

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

load_dotenv(override=True)

configure_otel_providers()


async def run_agui() -> None:
    """Start the AG-UI FastAPI server."""
    import uvicorn
    from agent_framework.ag_ui import add_agent_framework_fastapi_endpoint
    from fastapi import FastAPI

    from workflow import build_workflow

    agent, credential = await build_workflow()

    ag_agent = AgentFrameworkAgent(
        agent=agent,
        name="K8s Certinator AI",
        description=(
            "Multi-agent system for Kubernetes certification exam preparation "
            "(CKA, CKAD, CKS)."
        ),
        state_schema=build_state_schema(),
        predict_state_config=build_predict_state_config(),
        require_confirmation=False,
        orchestrators=[
            RequestInfoOrchestrator(),
            HumanInTheLoopOrchestrator(),
            PersistentDefaultOrchestrator(),
        ],
    )

    from config import AGUI_HOST, AGUI_PORT

    app = FastAPI(title="K8s Certinator AI — Kubernetes Certification Preparation")
    add_agent_framework_fastapi_endpoint(app=app, agent=ag_agent, path="/")

    from rate_limiter import RateLimiterMiddleware
    app.add_middleware(RateLimiterMiddleware)

    register_health_endpoints(app)

    config = uvicorn.Config(app=app, host=AGUI_HOST, port=AGUI_PORT)
    server = uvicorn.Server(config=config)

    try:
        await server.serve()
    finally:
        if credential is not None:
            await credential.close()


def main():
    """Launch the AG-UI server."""
    asyncio.run(run_agui())


if __name__ == "__main__":
    main()
