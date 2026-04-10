"""
K8s Certinator AI — Input Guard Executor

Screens every user message through the local regex-based safety layer
before forwarding to the CoordinatorExecutor.
"""

import logging
from typing import List

from agent_framework import (
    ChatMessage,
    Executor,
    WorkflowContext,
    handler,
)

import metrics
from executors import emit_response
from safety import validate_input, detect_prompt_injection, check_content_safety

logger = logging.getLogger(__name__)


class InputGuardExecutor(Executor):
    """Regex-based safety gate — screens user messages before LLM."""

    def __init__(self, id: str = "input-guard-executor"):
        super().__init__(id=id)

    @handler
    async def handle(
        self,
        messages: List[ChatMessage],
        ctx: WorkflowContext[List[ChatMessage]],
    ) -> None:
        user_text = self._latest_user_text(messages)

        if not user_text:
            await ctx.send_message(messages)
            return

        is_safe, refusal = validate_input(user_text)

        if is_safe:
            logger.debug("InputGuard: message passed safety checks.")
            await ctx.send_message(messages)
            return

        reason, category = self._classify_block(user_text)
        logger.warning(
            "InputGuard BLOCKED — reason=%s, category=%s", reason, category
        )
        metrics.safety_blocks.add(1, {"reason": reason, "category": category})
        await emit_response(ctx, self.id, refusal)

    @staticmethod
    def _latest_user_text(messages: List[ChatMessage]) -> str:
        from agent_framework import Role
        for msg in reversed(messages):
            if getattr(msg, "role", None) == Role.USER:
                for content in getattr(msg, "contents", []) or []:
                    text = getattr(content, "text", None)
                    if isinstance(text, str) and text.strip():
                        return text.strip()
        return ""

    @staticmethod
    def _classify_block(text: str) -> tuple[str, str]:
        injection = detect_prompt_injection(text)
        if injection:
            return "prompt_injection", "security"
        result = check_content_safety(text)
        if result and not result.is_safe:
            return result.category or "harmful_content", "content_safety"
        return "policy_violation", "exam_integrity"
