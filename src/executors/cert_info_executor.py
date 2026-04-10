"""
K8s Certinator AI — Certification Info Executor

Retrieves Kubernetes certification information using the
CertInfoAgent (with Kubernetes Docs MCP tool).

Graph position::

    CoordinatorExecutor ──► CertInfoExecutor ──► CriticExecutor
                              ▲                    │
                              └── RevisionRequest ─┘
"""

import logging

from agent_framework import (
    ChatAgent,
    ChatMessage,
    Executor,
    Role,
    WorkflowContext,
    handler,
)

import metrics
from executors import (
    emit_response,
    extract_response_text,
    get_user_friendly_error,
    safe_agent_run,
    update_workflow_progress,
)
from executors.models import RevisionRequest, RoutingDecision, SpecialistOutput
from tools.mcp import is_mcp_error

logger = logging.getLogger(__name__)


class CertInfoExecutor(Executor):
    """Retrieve Kubernetes certification information."""

    cert_info_agent: ChatAgent

    def __init__(self, cert_info_agent: ChatAgent, id: str = "certification-info-executor"):
        self.cert_info_agent = cert_info_agent
        super().__init__(id=id)

    @handler
    async def handle(
        self,
        decision: RoutingDecision,
        ctx: WorkflowContext[SpecialistOutput],
    ) -> None:
        await update_workflow_progress(
            ctx=ctx,
            route="certification-info",
            active_executor=self.id,
            message="K8s Cert Agent: Retrieving certification details from CNCF and kubernetes.io...",
            current_step=2,
            total_steps=3,
        )
        try:
            result_text = await self._fetch_cert_info(decision)
            metrics.mcp_calls.add(1, {"executor": "certification-info", "status": "success"})
        except Exception as exc:
            metrics.mcp_calls.add(1, {"executor": "certification-info", "status": "error"})
            if is_mcp_error(exc):
                logger.warning("CertInfo MCP unavailable: %s", exc)
            else:
                logger.error("CertInfo agent call failed: %s", exc, exc_info=True)
            await emit_response(
                ctx, self.id,
                get_user_friendly_error(
                    exc,
                    f"I couldn't retrieve information for **{decision.certification or 'that certification'}** right now. "
                    "Please check the official CNCF website at https://training.linuxfoundation.org/.",
                ),
            )
            return

        await ctx.send_message(
            SpecialistOutput(
                content=result_text,
                content_type="certification_info",
                source_executor_id=self.id,
                iteration=1,
                original_decision=decision,
            )
        )

    async def _fetch_cert_info(self, decision: RoutingDecision) -> str:
        cert = decision.certification or "CKA"
        messages = [
            {
                "role": "user",
                "content": (
                    f"Task: {decision.task}\n"
                    f"Certification: {cert}\n"
                    f"Context: {decision.context or 'General certification overview requested.'}\n\n"
                    f"Please retrieve and present complete information about the {cert} "
                    f"Kubernetes certification exam."
                ),
            }
        ]
        from agent_framework import ChatMessage, Role, TextContent
        chat_messages = [
            ChatMessage(
                role=Role.USER,
                contents=[TextContent(text=messages[0]["content"])],
            )
        ]
        response = await safe_agent_run(self.cert_info_agent, chat_messages)
        return extract_response_text(response)

    @handler
    async def handle_revision(
        self,
        request: RevisionRequest,
        ctx: WorkflowContext[SpecialistOutput],
    ) -> None:
        """Handle a revision request from the Critic."""
        await update_workflow_progress(
            ctx=ctx,
            route="certification-info",
            active_executor=self.id,
            message="K8s Cert Agent: Revising certification information based on feedback...",
            current_step=2,
            total_steps=3,
        )
        try:
            from agent_framework import ChatMessage, Role, TextContent
            messages = [
                ChatMessage(
                    role=Role.USER,
                    contents=[TextContent(
                        text=(
                            f"Task: {request.original_decision.task}\n"
                            f"Certification: {request.original_decision.certification}\n\n"
                            f"Previous response had these issues:\n"
                            + "\n".join(f"- {fb}" for fb in request.feedback)
                            + f"\n\nPrevious content:\n{request.previous_content}\n\n"
                            "Please provide a corrected, complete response addressing all issues."
                        )
                    )],
                )
            ]
            response = await safe_agent_run(self.cert_info_agent, messages)
            result_text = extract_response_text(response)
        except Exception as exc:
            logger.error("CertInfo revision failed: %s", exc, exc_info=True)
            result_text = request.previous_content

        await ctx.send_message(
            SpecialistOutput(
                content=result_text,
                content_type="certification_info",
                source_executor_id=self.id,
                iteration=request.iteration,
                original_decision=request.original_decision,
            )
        )
