"""
K8s Certinator AI — Learning Path Fetcher Executor

Workflow node that sits between CoordinatorExecutor and
StudyPlanGeneratorExecutor. Uses the K8sLearningPathFetcherAgent (which
has the Context7 MCP tool + k8s_catalog tool) to retrieve the official
Kubernetes study hierarchy (Exam Domains → Resources) for a certification.

Graph position::

    CoordinatorExecutor ──► LearningPathFetcherExecutor ──► StudyPlanGeneratorExecutor
"""

import json
import logging
import re
from typing import Any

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
from executors.models import (
    LearningPathFetcherResponse,
    LearningPathsData,
    RoutingDecision,
    StudyPlanFromQuizRequest,
)

logger = logging.getLogger(__name__)


class LearningPathFetcherExecutor(Executor):
    """Fetch official Kubernetes exam domains and study resources."""

    learning_path_agent: ChatAgent

    def __init__(
        self,
        learning_path_agent: ChatAgent,
        id: str = "learning-path-fetcher-executor",
    ):
        self.learning_path_agent = learning_path_agent
        super().__init__(id=id)

    @handler
    async def handle(
        self,
        decision: RoutingDecision,
        ctx: WorkflowContext[LearningPathsData],
    ) -> None:
        cert = decision.certification or "the requested certification"
        await update_workflow_progress(
            ctx=ctx,
            route="study-plan-generator",
            active_executor=self.id,
            message=(
                "Learning Path Fetcher Agent: Fetching Kubernetes exam domains "
                "and official kubernetes.io study resources..."
            ),
            current_step=2,
            total_steps=5,
        )
        logger.info("LearningPathFetcher: fetching paths for %s", cert)

        prompt = (
            f"Certification: {cert}\n\n"
            f"Student request context: {decision.task} — {decision.context}\n\n"
            "Use the fetch_exam_study_paths tool to get the official Kubernetes "
            "curriculum domains and resources for this certification, then optionally "
            "use the Context7 MCP for supplementary kubernetes.io documentation.\n\n"
            "After gathering all data via tool calls, return a single "
            "JSON object matching the LearningPathFetcherResponse schema with "
            "fields: examCode, examDomains, studyPaths."
        )
        response = await self._run_agent(prompt, cert, ctx)
        if response is None:
            return

        study_paths, exam_domains = self._extract_study_paths(response, cert)

        logger.info(
            "LearningPathFetcher: found %d study paths for %s",
            len(study_paths),
            cert,
        )

        await ctx.send_message(
            LearningPathsData(
                certification=cert,
                exam_domains=exam_domains,
                study_paths=study_paths,
                original_decision=decision,
            )
        )

    @handler
    async def handle_quiz_study_plan(
        self,
        request: StudyPlanFromQuizRequest,
        ctx: WorkflowContext[LearningPathsData],
    ) -> None:
        """Fetch study paths for a post-quiz focused study plan."""
        cert = request.certification
        await update_workflow_progress(
            ctx=ctx,
            route="study-plan-generator",
            active_executor=self.id,
            message=(
                "Learning Path Fetcher Agent: Fetching focused study paths "
                "for weak exam domains..."
            ),
            current_step=2,
            total_steps=5,
        )
        logger.info(
            "LearningPathFetcher: fetching paths for post-quiz study plan (%s, weak: %s)",
            cert,
            request.weak_topics,
        )

        weak_str = ", ".join(request.weak_topics)
        prompt = (
            f"Certification: {cert}\n\n"
            f"The student needs help with these specific exam domains: {weak_str}\n\n"
            "Use the fetch_exam_study_paths tool to get the official Kubernetes "
            "curriculum data for this certification. Focus on the weak domains above.\n\n"
            "After gathering all data via tool calls, return a single "
            "JSON object matching the LearningPathFetcherResponse schema."
        )
        response = await self._run_agent(prompt, cert, ctx)
        if response is None:
            return

        study_paths, exam_domains = self._extract_study_paths(response, cert)

        logger.info(
            "LearningPathFetcher: found %d study paths for post-quiz study plan (%s)",
            len(study_paths),
            cert,
        )
        await ctx.send_message(
            LearningPathsData(
                certification=cert,
                exam_domains=exam_domains,
                study_paths=study_paths,
                original_decision=request.original_decision,
            )
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _run_agent(
        self,
        prompt: str,
        cert: str,
        ctx: WorkflowContext,
    ) -> Any | None:
        messages = [ChatMessage(role=Role.USER, text=prompt)]
        try:
            response = await safe_agent_run(self.learning_path_agent, messages)
            metrics.mcp_calls.add(
                1, {"executor": "learning-path-fetcher", "status": "success"}
            )
            return response
        except Exception as exc:
            metrics.mcp_calls.add(
                1, {"executor": "learning-path-fetcher", "status": "error"}
            )
            logger.error(
                "LearningPathFetcher agent call failed for %s: %s",
                cert,
                exc,
                exc_info=True,
            )
            await emit_response(
                ctx,
                self.id,
                get_user_friendly_error(
                    exc,
                    "I encountered an issue retrieving that information. Please try again.",
                ),
            )
            return None

    @staticmethod
    def _normalize_llm_keys(data: dict) -> dict:
        """Normalise common LLM key variations to the canonical schema."""
        # examCode / exam_code normalisation
        if "exam_code" in data and "examCode" not in data:
            data["examCode"] = data.pop("exam_code")
        # examDomains / exam_domains
        if "exam_domains" in data and "examDomains" not in data:
            data["examDomains"] = data.pop("exam_domains")
        # studyPaths / study_paths
        if "study_paths" in data and "studyPaths" not in data:
            data["studyPaths"] = data.pop("study_paths")

        # Domain items: "name" → "domain_name" inside ExamDomain
        for key in ("examDomains", "exam_domains"):
            if key in data and isinstance(data[key], list):
                for item in data[key]:
                    if (
                        isinstance(item, dict)
                        and "name" in item
                        and "domain_name" not in item
                    ):
                        item["domain_name"] = item.pop("name")

        return data

    @staticmethod
    def _parse_response_value(response: Any) -> LearningPathFetcherResponse | None:
        """Parse the agent response into a LearningPathFetcherResponse."""
        structured = getattr(response, "value", None)

        if isinstance(structured, LearningPathFetcherResponse):
            return structured

        if isinstance(structured, dict):
            try:
                normalised = LearningPathFetcherExecutor._normalize_llm_keys(structured)
                return LearningPathFetcherResponse.model_validate(normalised)
            except Exception:
                pass

        text = None
        if isinstance(structured, str):
            text = structured
        elif hasattr(response, "value") and isinstance(response.value, str):
            text = response.value

        if text is None:
            text = extract_response_text(response) or None

        if text:
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
                    return LearningPathFetcherResponse.model_validate(normalised)
            except (json.JSONDecodeError, Exception):
                pass

            json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
            if json_match:
                try:
                    data = json.loads(json_match.group(1))
                    if isinstance(data, dict):
                        normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
                        return LearningPathFetcherResponse.model_validate(normalised)
                except (json.JSONDecodeError, Exception):
                    pass

            brace_match = re.search(r"\{.*\}", text, re.DOTALL)
            if brace_match:
                try:
                    data = json.loads(brace_match.group(0))
                    if isinstance(data, dict):
                        normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
                        return LearningPathFetcherResponse.model_validate(normalised)
                except (json.JSONDecodeError, Exception):
                    pass

        return None

    @staticmethod
    def _extract_study_paths(
        response: Any, cert: str
    ) -> tuple[list[dict], list[dict]]:
        """Extract structured study paths from an agent response.

        Returns (study_paths, exam_domains).
        Falls back to a minimal placeholder if structured output is missing.
        """
        parsed = LearningPathFetcherExecutor._parse_response_value(response)
        if parsed and parsed.study_paths:
            paths = [sp.model_dump(mode="python") for sp in parsed.study_paths]
            domains = [ed.model_dump(mode="python") for ed in parsed.exam_domains]
            return paths, domains

        logger.warning(
            "LearningPathFetcher: structured output missing; "
            "returning fallback study paths for %s",
            cert,
        )
        cert_slug = cert.lower()
        return [
            {
                "title": f"{cert} General Kubernetes Study",
                "url": f"https://kubernetes.io/docs/concepts/",
                "duration_minutes": 480.0,
                "resource_count": 0,
                "resources": [],
            }
        ], []
