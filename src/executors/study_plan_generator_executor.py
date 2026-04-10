"""
K8s Certinator AI — Study Plan Generator Executor

Converts structured Kubernetes exam domain data into a concrete,
week-by-week study plan.  Receives ``LearningPathsData`` from
``LearningPathFetcherExecutor``, computes a deterministic schedule,
and asks the StudyPlanGeneratorAgent to format it as Markdown.
Output flows to ``CriticExecutor`` for quality validation.

Graph position::

    LearningPathFetcherExecutor ──► StudyPlanGeneratorExecutor ──► CriticExecutor
                                            ▲                          │
                                            └──── RevisionRequest ─────┘
"""

import logging
import re
from datetime import datetime

from agent_framework import (
    ChatAgent,
    ChatMessage,
    Executor,
    Role,
    WorkflowContext,
    handler,
)

from executors import (
    emit_response,
    extract_response_text,
    get_user_friendly_error,
    safe_agent_run,
    update_workflow_progress,
)
from executors.models import (
    LearningPathsData,
    RevisionRequest,
    ScheduleResult,
    SpecialistOutput,
    StudyConstraints,
)
from tools.schedule import compute_schedule

logger = logging.getLogger(__name__)


class StudyPlanGeneratorExecutor(Executor):
    """Generate a week-by-week Kubernetes study plan from exam domains + resources."""

    study_plan_agent: ChatAgent

    def __init__(
        self,
        study_plan_agent: ChatAgent,
        id: str = "study-plan-generator-executor",
    ):
        self.study_plan_agent = study_plan_agent
        super().__init__(id=id)

    @handler
    async def handle(
        self,
        data: LearningPathsData,
        ctx: WorkflowContext[SpecialistOutput],
    ) -> None:
        await update_workflow_progress(
            ctx=ctx,
            route="study-plan-generator",
            active_executor=self.id,
            message="Study Plan Agent: Building a week-by-week Kubernetes study schedule...",
            current_step=3,
            total_steps=5,
        )
        try:
            plan_text = await self._generate_plan(data)
        except Exception as exc:
            logger.error("StudyPlanGenerator agent call failed: %s", exc, exc_info=True)
            await emit_response(
                ctx,
                self.id,
                get_user_friendly_error(
                    exc,
                    "I encountered an issue generating the study plan. Please try again.",
                ),
            )
            return

        await ctx.send_message(
            SpecialistOutput(
                content=plan_text,
                content_type="study_plan",
                source_executor_id=self.id,
                iteration=1,
                original_decision=data.original_decision,
            )
        )

    @handler
    async def handle_revision(
        self,
        revision: RevisionRequest,
        ctx: WorkflowContext[SpecialistOutput],
    ) -> None:
        await update_workflow_progress(
            ctx=ctx,
            route="study-plan-generator",
            active_executor=self.id,
            message="Study Plan Agent: Refining the study schedule based on quality review...",
            current_step=3,
            total_steps=5,
        )
        cert = revision.original_decision.certification or "the requested certification"
        feedback_text = "\n".join(f"- {f}" for f in revision.feedback)
        prompt = (
            f"Revise and improve the following study plan for {cert}.\n\n"
            f"Previous plan:\n---\n{revision.previous_content}\n---\n\n"
            f"Reviewer feedback:\n{feedback_text}\n\n"
            f"Student request: {revision.original_decision.task}\n"
            f"Student context: {revision.original_decision.context}\n"
            "Please address all feedback points. "
            "Do NOT recalculate hours — use the same schedule data."
        )
        plan_messages = [ChatMessage(role=Role.USER, text=prompt)]
        logger.info(
            "StudyPlanGenerator revision (iteration %d): %s",
            revision.iteration,
            cert,
        )
        try:
            response = await safe_agent_run(self.study_plan_agent, plan_messages)
        except Exception as exc:
            logger.error(
                "StudyPlanGenerator revision agent call failed: %s",
                exc,
                exc_info=True,
            )
            await emit_response(
                ctx,
                self.id,
                get_user_friendly_error(
                    exc,
                    "I encountered an issue refining the study plan. Please try again.",
                ),
            )
            return

        plan_text = extract_response_text(response) or "I could not generate a study plan at this time."
        await ctx.send_message(
            SpecialistOutput(
                content=plan_text,
                content_type="study_plan",
                source_executor_id=self.id,
                iteration=revision.iteration,
                original_decision=revision.original_decision,
            )
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _generate_plan(self, data: LearningPathsData) -> str:
        cert = data.certification or "the requested certification"
        decision = data.original_decision
        constraints = self._derive_study_constraints(
            task=decision.task,
            context=decision.context,
        )
        logger.info(
            "StudyPlanGenerator: invoking compute_schedule "
            "(hours_per_week=%s, total_weeks=%s)",
            constraints.hours_per_week,
            constraints.total_weeks,
        )

        schedule = compute_schedule(
            study_paths=data.study_paths,
            hours_per_week=constraints.hours_per_week,
            total_weeks=constraints.total_weeks,
        )
        schedule_pretty = schedule.model_dump_json(indent=2)

        prompt = (
            f"Create a personalised study plan for the {cert} Kubernetes certification.\n\n"
            f"Student request: {decision.task}\n"
            f"Student context: {decision.context}\n\n"
            f"Computed schedule JSON (already calculated — do NOT recalculate):\n"
            f"```json\n{schedule_pretty}\n```\n\n"
            "Convert this schedule to a student-friendly Markdown response. "
            "Do NOT return JSON. "
            "Include: summary, week-by-week plan grouped by exam domain, "
            "domain coverage table, skipped resources (if any), "
            "scheduler notes, exam tips (Killer.sh, minikube, hands-on labs), "
            "and exam registration link for "
            f"https://training.linuxfoundation.org/."
        )
        plan_messages = [ChatMessage(role=Role.USER, text=prompt)]
        logger.info("StudyPlanGenerator: running plan for %s", cert)
        try:
            response = await safe_agent_run(self.study_plan_agent, plan_messages)
            plan_text = extract_response_text(response) or "I could not generate a study plan at this time."
        except Exception as exc:
            logger.error(
                "StudyPlanGenerator agent call failed for %s: %s",
                cert,
                exc,
                exc_info=True,
            )
            raise

        if self._looks_like_json(plan_text):
            logger.warning(
                "StudyPlanGenerator: agent returned JSON; "
                "using deterministic Markdown fallback"
            )
            return self._render_markdown_from_schedule(
                cert=cert,
                schedule=schedule,
                constraints=constraints,
            )
        return plan_text

    @staticmethod
    def _looks_like_json(text: str) -> bool:
        candidate = text.strip()
        return (candidate.startswith("{") and candidate.endswith("}")) or (
            candidate.startswith("[") and candidate.endswith("]")
        )

    @staticmethod
    def _derive_study_constraints(task: str, context: str) -> StudyConstraints:
        text = f"{task} {context}".lower()

        hours_per_week = 10.0
        match_week = re.search(r"(\d+(?:\.\d+)?)\s*hours?\s*(?:per|/)\s*week", text)
        match_day = re.search(r"(\d+(?:\.\d+)?)\s*hours?\s*(?:per|/)\s*day", text)
        if match_week:
            hours_per_week = float(match_week.group(1))
        elif match_day:
            hours_per_week = float(match_day.group(1)) * 7.0

        total_weeks = 8
        match_weeks = re.search(r"(\d+)\s*weeks?", text)
        if match_weeks:
            total_weeks = max(1, int(match_weeks.group(1)))

        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
            match = re.search(
                r"(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})", text
            )
            if not match:
                continue
            try:
                exam_date = datetime.strptime(match.group(1), fmt).date()
                today = datetime.utcnow().date()
                days_delta = (exam_date - today).days
                if days_delta > 0:
                    total_weeks = max(1, days_delta // 7)
                break
            except ValueError:
                continue

        return StudyConstraints(
            hours_per_week=hours_per_week,
            total_weeks=total_weeks,
        )

    @staticmethod
    def _render_markdown_from_schedule(
        cert: str,
        schedule: ScheduleResult,
        constraints: StudyConstraints,
    ) -> str:
        lines: list[str] = []
        lines.append(f"# {cert} Study Plan")
        lines.append("")
        lines.append(f"- **Timeline:** {constraints.total_weeks} weeks")
        lines.append(f"- **Availability:** {constraints.hours_per_week:.1f} hours/week")
        lines.append(f"- **Coverage:** {schedule.coverage_pct}% of resources included")
        lines.append(
            f"- **Study time:** "
            f"{schedule.total_hours_planned}h planned / "
            f"{schedule.total_hours_available}h available"
        )
        lines.append("")

        for week in schedule.weekly_plan:
            lines.append(f"## Week {week.week} ({week.hours}h)")
            current_domain = None
            for item in week.items:
                if item.exam_domain != current_domain:
                    weight_str = (
                        f" ({item.exam_weight_pct}%)" if item.exam_weight_pct else ""
                    )
                    lines.append(f"\n**{item.exam_domain}{weight_str}**")
                    current_domain = item.exam_domain
                if item.url:
                    lines.append(f"- [{item.resource}]({item.url}) — {item.hours}h")
                else:
                    lines.append(f"- {item.resource} — {item.hours}h")
            lines.append("")

        if schedule.skill_summary:
            lines.append("## Exam Domain Coverage")
            lines.append(
                "| Exam Domain | Weight | Total Time | Resources Included | Resources Skipped |"
            )
            lines.append("|---|---:|---:|---:|---:|")
            for sk in schedule.skill_summary:
                hours_str = f"{round(sk.total_minutes / 60, 1)}h"
                weight_str = f"{sk.exam_weight_pct}%" if sk.exam_weight_pct else "—"
                lines.append(
                    f"| {sk.exam_domain} | "
                    f"{weight_str} | "
                    f"{hours_str} | "
                    f"{sk.resources_included} | "
                    f"{sk.resources_skipped} |"
                )
            lines.append("")

        if schedule.skipped_modules:
            lines.append("## Excluded Resources (time budget)")
            for sm in schedule.skipped_modules[:5]:
                lines.append(
                    f"- [{sm.resource}]({sm.url}) "
                    f"({round(sm.duration_minutes / 60, 1)}h)"
                )
            if len(schedule.skipped_modules) > 5:
                lines.append(
                    f"- *…and {len(schedule.skipped_modules) - 5} more.*"
                )
            lines.append("")

        for note in schedule.notes:
            lines.append(f"> {note}")
        lines.append("")
        lines.append(
            "> **Register:** https://training.linuxfoundation.org/"
        )

        return "\n".join(lines)
