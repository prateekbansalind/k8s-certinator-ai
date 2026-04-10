"""
K8s Certinator AI — Coordinator Executor
"""

import logging
from typing import Any

from agent_framework import (
    ChatAgent,
    ChatMessage,
    Executor,
    WorkflowContext,
    handler,
)

import metrics
from executors import (
    emit_response,
    get_user_friendly_error,
    safe_agent_run,
    update_workflow_progress,
)
from executors.models import CoordinatorResponse, RoutingDecision

logger = logging.getLogger(__name__)


class CoordinatorExecutor(Executor):
    """Analyse user intent and emit a RoutingDecision."""

    agent: ChatAgent

    def __init__(self, agent: ChatAgent, id: str = "coordinator-executor"):
        self.agent = agent
        super().__init__(id=id)

    @handler
    async def handle(
        self,
        messages: list[ChatMessage],
        ctx: WorkflowContext[RoutingDecision],
    ) -> None:
        try:
            response = await safe_agent_run(
                self.agent,
                messages,
                response_format=CoordinatorResponse,
            )
        except Exception as exc:
            logger.error("Coordinator agent call failed: %s", exc, exc_info=True)
            await emit_response(
                ctx,
                self.id,
                get_user_friendly_error(
                    exc,
                    "I encountered an issue processing your request. Please try again.",
                ),
            )
            return

        decision = self._extract_routing(response)
        logger.info(
            "Routing → %s (cert=%s) | reasoning: %s",
            decision.route,
            decision.certification or "n/a",
            (decision.reasoning or "")[:200],
        )
        metrics.routing_decisions.add(1, {"route": decision.route})

        route_totals = {
            "certification-info": 3,
            "study-plan-generator": 5,
            "practice-questions": 3,
            "general": 2,
        }
        route_messages = {
            "certification-info": "Coordinator: Routing to Kubernetes certification specialist...",
            "study-plan-generator": "Coordinator: Routing to study plan workflow...",
            "practice-questions": "Coordinator: Routing to practice quiz workflow...",
            "general": "Coordinator: Preparing a direct answer...",
        }
        route = decision.route if decision.route in route_totals else "general"

        await update_workflow_progress(
            ctx=ctx,
            route=route,
            active_executor=self.id,
            message=route_messages.get(route, "Coordinator: Routing your request..."),
            current_step=1,
            total_steps=route_totals.get(route, 2),
            reasoning=decision.reasoning or "",
        )

        await ctx.send_message(decision)

    @staticmethod
    def _extract_routing(response: Any) -> RoutingDecision:
        """Extract a RoutingDecision from structured response output."""
        value = getattr(response, "value", None)
        if isinstance(value, CoordinatorResponse):
            return RoutingDecision(
                reasoning=value.reasoning,
                route=value.route,
                task=value.task,
                certification=value.certification or "",
                context=value.context or "",
                response=value.response or "",
            )

        # Fallback to text extraction
        from executors import extract_response_text
        text = extract_response_text(response)
        return RoutingDecision(
            route="general",
            task="Direct response",
            response=text or "I'm here to help you prepare for Kubernetes certifications (CKA, CKAD, CKS). What would you like to know?",
        )
