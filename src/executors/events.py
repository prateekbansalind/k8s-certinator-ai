"""
K8s Certinator AI — Executor Event Emission Helpers
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from agent_framework import (
    AgentRunResponseUpdate,
    AgentRunUpdateEvent,
    ChatMessage,
    FunctionCallContent,
    FunctionResultContent,
    Role,
    TextContent,
    WorkflowContext,
)

from executors.retry import safe_agent_run_stream

logger = logging.getLogger(__name__)


async def stream_and_accumulate(
    ctx: WorkflowContext,
    executor_id: str,
    agent: Any,
    messages: list[ChatMessage],
    fallback: str = "",
) -> str:
    """Stream agent tokens to the user while accumulating the full text."""
    accumulated = ""
    response_id = str(uuid4())
    async for update in safe_agent_run_stream(agent, messages):
        for content in getattr(update, "contents", None) or []:
            text = getattr(content, "text", None)
            if isinstance(text, str) and text:
                accumulated += text
                await ctx.add_event(
                    AgentRunUpdateEvent(
                        executor_id,
                        data=AgentRunResponseUpdate(
                            contents=[TextContent(text=text)],
                            role=Role.ASSISTANT,
                            response_id=response_id,
                        ),
                    )
                )
    return accumulated if accumulated.strip() else fallback


async def emit_response(
    ctx: WorkflowContext,
    executor_id: str,
    text: str,
) -> None:
    """Emit a complete text response to the user in a single event."""
    response_id = str(uuid4())
    await ctx.add_event(
        AgentRunUpdateEvent(
            executor_id,
            data=AgentRunResponseUpdate(
                contents=[TextContent(text=text)],
                role=Role.ASSISTANT,
                response_id=response_id,
            ),
        )
    )


async def emit_response_streamed(
    ctx: WorkflowContext,
    executor_id: str,
    text: str,
    chunk_size: int = 40,
) -> None:
    """Emit text in chunks to produce a typewriter effect in the UI."""
    response_id = str(uuid4())
    for i in range(0, len(text), chunk_size):
        chunk = text[i : i + chunk_size]
        await ctx.add_event(
            AgentRunUpdateEvent(
                executor_id,
                data=AgentRunResponseUpdate(
                    contents=[TextContent(text=chunk)],
                    role=Role.ASSISTANT,
                    response_id=response_id,
                ),
            )
        )


async def emit_state_snapshot(
    ctx: WorkflowContext,
    executor_id: str,
    tool_name: str,
    tool_argument: str,
    state_value: Any,
) -> None:
    """Emit a shared-state update as a synthetic tool-call/result pair."""
    call_id = str(uuid4())
    arguments = json.dumps({tool_argument: state_value})

    await ctx.add_event(
        AgentRunUpdateEvent(
            executor_id,
            data=AgentRunResponseUpdate(
                contents=[
                    FunctionCallContent(
                        call_id=call_id,
                        name=tool_name,
                        arguments=arguments,
                    )
                ],
                role=Role.ASSISTANT,
                response_id=str(uuid4()),
            ),
        )
    )
    await ctx.add_event(
        AgentRunUpdateEvent(
            executor_id,
            data=AgentRunResponseUpdate(
                contents=[
                    FunctionResultContent(
                        call_id=call_id,
                        result="State updated.",
                    )
                ],
                role=Role.TOOL,
                response_id=str(uuid4()),
            ),
        )
    )


async def update_workflow_progress(
    ctx: WorkflowContext,
    route: str,
    active_executor: str,
    message: str,
    current_step: int,
    total_steps: int,
    status: str = "in_progress",
    reasoning: str = "",
) -> None:
    """Emit a workflow_progress shared-state update."""
    await emit_state_snapshot(
        ctx=ctx,
        executor_id=active_executor,
        tool_name="update_workflow_progress",
        tool_argument="workflow_progress",
        state_value={
            "route": route,
            "active_executor": active_executor,
            "message": message,
            "current_step": current_step,
            "total_steps": total_steps,
            "status": status,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "reasoning": reasoning,
        },
    )
