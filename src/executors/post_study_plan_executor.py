"""
K8s Certinator AI — Post-Study-Plan Executor

HITL executor that offers practice questions after a study plan has been
approved by the Critic.

Graph position::

    CriticExecutor ──[study-plan-generator PASS]──► PostStudyPlanExecutor
                                             ├── HITL YES → RoutingDecision
                                             │               → PracticeQuestionsExecutor
                                             └── HITL NO  → end
"""

import logging

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
    response_handler,
)

import metrics
from executors import (
    emit_response,
    emit_response_streamed,
    emit_state_snapshot,
    is_affirmative_reply,
    update_workflow_progress,
)
from executors.models import ApprovedStudyPlanOutput, RoutingDecision

logger = logging.getLogger(__name__)

POST_STUDY_PLAN_CTX_KEY = "post_study_plan_context"


class PostStudyPlanExecutor(Executor):
    """Offer practice questions after a Kubernetes study plan is delivered."""

    def __init__(self, id: str = "post-study-plan-executor"):
        super().__init__(id=id)

    @handler
    async def handle(
        self,
        approved: ApprovedStudyPlanOutput,
        ctx: WorkflowContext[RoutingDecision],
    ) -> None:
        await update_workflow_progress(
            ctx=ctx,
            route="study-plan-generator",
            active_executor=self.id,
            message="Study plan is ready.",
            current_step=5,
            total_steps=5,
            status="completed",
        )

        await emit_response_streamed(ctx, self.id, approved.content)

        cert = approved.certification or "your Kubernetes certification"
        context_data = {
            "certification": approved.certification,
            "context": approved.original_decision.context,
        }
        await ctx.shared_state.set(POST_STUDY_PLAN_CTX_KEY, context_data)
        await emit_state_snapshot(
            ctx=ctx,
            executor_id=self.id,
            tool_name="update_post_study_plan_context",
            tool_argument="context",
            state_value=context_data,
        )

        offer = (
            f"Would you like some practice questions for **{cert}** "
            "based on your study plan?"
        )
        await ctx.request_info(
            request_data={
                "type": "practice_offer",
                "prompt": offer,
                "certification": cert,
            },
            response_type=str,
        )

    @response_handler
    async def on_practice_offer(
        self,
        original_request: dict,
        answer: str,
        ctx: WorkflowContext[RoutingDecision],
    ) -> None:
        affirmative = is_affirmative_reply(answer)
        metrics.hitl_practice_offers.add(1, {"accepted": str(affirmative).lower()})

        state = await ctx.shared_state.get(POST_STUDY_PLAN_CTX_KEY)
        cert = state.get("certification", "") if state else ""
        context = state.get("context", "") if state else ""

        if affirmative:
            await update_workflow_progress(
                ctx=ctx,
                route="practice",
                active_executor=self.id,
                message="Starting practice questions based on your study plan...",
                current_step=1,
                total_steps=1,
                status="in_progress",
            )
            await ctx.send_message(
                RoutingDecision(
                    route="practice-questions",
                    task=f"Generate practice questions for {cert}",
                    certification=cert,
                    context=f"Based on study plan. {context}",
                )
            )
        else:
            await emit_response(
                ctx, self.id,
                "No problem! You can always come back for practice questions later. "
                "Good luck with your Kubernetes certification studies!",
            )
