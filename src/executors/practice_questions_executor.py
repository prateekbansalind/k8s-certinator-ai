"""
K8s Certinator AI — Practice Questions Executor

HITL-driven executor that generates Kubernetes certification practice questions,
presents them to the student in a single quiz session, scores the results, and
optionally routes to the study plan pipeline for weak exam domains.

Uses two HITL round-trips:
1. ``quiz_session``   — all questions sent to the frontend at once.
2. ``study_plan_offer`` — post-quiz offer (only when the student fails).

Graph position::

    CoordinatorExecutor ──► PracticeQuestionsExecutor (HITL)
                              ├── PASS  → congratulations (terminal)
                              └── FAIL  → HITL study plan offer
                                    ├── YES → StudyPlanFromQuizRequest
                                    │         → LearningPathFetcher pipeline
                                    └── NO  → end
"""

import logging
from typing import Any
from uuid import uuid4

from agent_framework import (
    ChatAgent,
    ChatMessage,
    Executor,
    Role,
    WorkflowContext,
    handler,
    response_handler,
)

import metrics
from config import DEFAULT_PRACTICE_QUESTIONS
from executors import (
    emit_response,
    emit_state_snapshot,
    extract_response_text,
    get_user_friendly_error,
    is_affirmative_reply,
    safe_agent_run,
    update_workflow_progress,
)
from executors.models import (
    PracticeQuestion,
    QuizState,
    RoutingDecision,
    StudyPlanFromQuizRequest,
)
from executors.quiz_feedback import fallback_feedback, generate_feedback_report
from tools.practice import (
    PASS_THRESHOLD_PCT,
    extract_question_count,
    parse_answer_payload,
    parse_questions,
    score_quiz,
    validate_questions,
)
from tools.k8s_catalog import fetch_exam_study_paths

logger = logging.getLogger(__name__)

MAX_VALIDATION_RETRIES = 2
QUIZ_STATE_KEY = "active_quiz_state"


class PracticeQuestionsExecutor(Executor):
    """Orchestrate an interactive Kubernetes certification practice quiz."""

    practice_agent: ChatAgent

    def __init__(
        self,
        practice_agent: ChatAgent,
        id: str = "practice-questions-executor",
    ):
        self.practice_agent = practice_agent
        super().__init__(id=id)

    # ------------------------------------------------------------------
    # Entry: generate questions and send the full quiz session
    # ------------------------------------------------------------------

    @handler
    async def handle(
        self,
        decision: RoutingDecision,
        ctx: WorkflowContext[StudyPlanFromQuizRequest],
    ) -> None:
        cert = decision.certification or "CKA"
        topics = self._fetch_exam_topics(cert)
        question_count = extract_question_count(decision, default=DEFAULT_PRACTICE_QUESTIONS)

        try:
            questions = await self._validate_and_regenerate(
                cert, topics, question_count, decision.context
            )
        except Exception as exc:
            logger.error(
                "PracticeQuestions: question generation failed for %s: %s",
                cert, exc, exc_info=True,
            )
            await emit_response(
                ctx, self.id,
                get_user_friendly_error(
                    exc,
                    "I encountered an issue generating practice questions. "
                    "Please try again.",
                ),
            )
            return

        if not questions:
            await emit_response(
                ctx, self.id,
                "I could not generate practice questions at this time. Please try again.",
            )
            return

        quiz_state = QuizState(
            quiz_id=str(uuid4()),
            certification=cert,
            questions=questions,
            current_index=0,
            answers=[],
            status="in_progress",
            topics=list({q.topic for q in questions}),
        )
        await ctx.shared_state.set(QUIZ_STATE_KEY, quiz_state.model_dump())
        await emit_state_snapshot(
            ctx=ctx,
            executor_id=self.id,
            tool_name="update_active_quiz_state",
            tool_argument="quiz_state",
            state_value=quiz_state.model_dump(),
        )

        intro = (
            f"**{cert} Practice Quiz** — {len(questions)} questions\n\n"
            "Answer each question by selecting **A**, **B**, **C**, or **D**.\n"
            "You'll receive your score and detailed feedback at the end.\n\n---"
        )
        await emit_response(ctx, self.id, intro)

        serialised_questions = [
            {
                "question_number": q.question_number,
                "question_text": q.question_text,
                "options": q.options,
                "topic": q.topic,
                "difficulty": q.difficulty,
            }
            for q in questions
        ]
        await ctx.request_info(
            request_data={
                "type": "quiz_session",
                "certification": cert,
                "questions": serialised_questions,
                "total_questions": len(questions),
            },
            response_type=str,
        )

    # ------------------------------------------------------------------
    # HITL: unified response handler
    # ------------------------------------------------------------------

    @response_handler
    async def on_hitl_response(
        self,
        original_request: dict,
        answer: str,
        ctx: WorkflowContext[StudyPlanFromQuizRequest],
    ) -> None:
        state_data = await ctx.shared_state.get(QUIZ_STATE_KEY)
        if not state_data:
            await emit_response(
                ctx, self.id,
                "Quiz session not found. Please start a new quiz.",
            )
            return

        state = QuizState.model_validate(state_data)

        if state.status == "in_progress":
            await self._process_quiz_answers(state, answer, ctx)
        else:
            await self._process_study_plan_offer(state, answer, ctx)

    # ------------------------------------------------------------------
    # Bulk quiz answer processing
    # ------------------------------------------------------------------

    async def _process_quiz_answers(
        self, state: QuizState, answer: str, ctx: WorkflowContext
    ) -> None:
        answers_map = parse_answer_payload(answer, len(state.questions))
        ordered: list[str] = []
        for q in state.questions:
            letter = answers_map.get(str(q.question_number), "X")
            ordered.append(letter)

        state.answers = ordered
        state.current_index = len(state.questions)
        state.status = "completed"

        await ctx.shared_state.set(QUIZ_STATE_KEY, state.model_dump())
        await emit_state_snapshot(
            ctx=ctx,
            executor_id=self.id,
            tool_name="update_active_quiz_state",
            tool_argument="quiz_state",
            state_value=state.model_dump(),
        )
        await self._score_and_report(state, ctx)

    # ------------------------------------------------------------------
    # Study plan offer processing
    # ------------------------------------------------------------------

    async def _process_study_plan_offer(
        self, state: QuizState, answer: str, ctx: WorkflowContext
    ) -> None:
        affirmative = is_affirmative_reply(answer)
        metrics.hitl_study_plan_offers.add(1, {"accepted": str(affirmative).lower()})

        if affirmative:
            q_dicts = [q.model_dump() for q in state.questions]
            result = score_quiz(q_dicts, state.answers)
            weak = result.get("weak_topics", []) or state.topics

            await emit_response(
                ctx, self.id,
                f"Great! I'll create a focused study plan for your weak areas: "
                f"**{', '.join(weak)}**.\n\nPlease wait while I prepare it...",
            )
            await ctx.send_message(
                StudyPlanFromQuizRequest(
                    certification=state.certification,
                    weak_topics=weak,
                    quiz_score=result.get("overall_percentage", 0),
                    original_decision=RoutingDecision(
                        route="study-plan-generator",
                        task=(
                            f"Create a focused study plan for {state.certification} "
                            "targeting weak exam domains"
                        ),
                        certification=state.certification,
                        context=(
                            f"Focus on weak domains from practice quiz "
                            f"(score: {result.get('overall_percentage', 0)}%): "
                            f"{', '.join(weak)}"
                        ),
                    ),
                )
            )
        else:
            await emit_response(
                ctx, self.id,
                "No problem! When you're ready to study or practice again, "
                "just let me know. Good luck with your Kubernetes certification!",
            )

    # ------------------------------------------------------------------
    # Internal: validated question generation
    # ------------------------------------------------------------------

    async def _validate_and_regenerate(
        self,
        cert: str,
        topics: list[dict],
        count: int,
        focus_context: str = "",
    ) -> list[PracticeQuestion]:
        expected_topic_names = [t.get("name", "") for t in topics]
        prior_violations: list[str] = []
        questions: list[PracticeQuestion] = []

        for attempt in range(1, MAX_VALIDATION_RETRIES + 2):
            questions = await self._generate_questions(
                cert, topics, count, focus_context,
                prior_violations=prior_violations if prior_violations else None,
            )
            q_dicts = [q.model_dump() for q in questions]
            violations = validate_questions(q_dicts, expected_topic_names, count)

            if not violations:
                if attempt > 1:
                    logger.info(
                        "PracticeQuestions: validation passed on attempt %d for %s.",
                        attempt, cert,
                    )
                return questions

            logger.warning(
                "PracticeQuestions: validation attempt %d/%d failed for %s: %s",
                attempt, MAX_VALIDATION_RETRIES + 1, cert, violations,
            )
            if attempt <= MAX_VALIDATION_RETRIES:
                prior_violations = violations
            else:
                logger.warning(
                    "PracticeQuestions: delivering questions with %d "
                    "unresolved violation(s) after %d attempts for %s.",
                    len(violations), MAX_VALIDATION_RETRIES + 1, cert,
                )

        return questions

    async def _generate_questions(
        self,
        cert: str,
        topics: list[dict],
        count: int,
        focus_context: str = "",
        prior_violations: list[str] | None = None,
    ) -> list[PracticeQuestion]:
        topic_lines = "\n".join(
            f"- {t['name']} ({t.get('weight_pct', 0)}%)" for t in topics
        )
        violations_block = ""
        if prior_violations:
            violations_block = (
                "\n\nFix these violations from the previous attempt:\n"
                + "\n".join(f"- {v}" for v in prior_violations)
            )

        focus_block = f"\nFocus area: {focus_context}" if focus_context else ""

        prompt = (
            f"Generate exactly {count} multiple-choice practice questions for "
            f"the {cert} Kubernetes certification exam.{focus_block}\n\n"
            f"Exam domains and weights:\n{topic_lines}\n\n"
            "Requirements:\n"
            "- Each question must have a unique question_number (1 to N)\n"
            "- Each question must have exactly 4 options (A, B, C, D)\n"
            "- Each question must specify the correct_answer (A/B/C/D)\n"
            "- Include a brief explanation for the correct answer\n"
            "- Assign a topic matching one of the exam domains above\n"
            "- Assign a difficulty: easy, medium, or hard\n"
            "- Include realistic kubectl commands, YAML snippets, and "
            "  scenario-based questions appropriate for the exam\n"
            f"- For CKS: include security-specific scenarios (RBAC, PSA, Falco, etc.)\n"
            f"{violations_block}\n\n"
            "Return ONLY a valid JSON array of question objects. "
            "Do not include any other text."
        )
        response = await safe_agent_run(
            self.practice_agent,
            [ChatMessage(role=Role.USER, text=prompt)],
        )
        raw_text = extract_response_text(response) or "[]"
        return parse_questions(raw_text)

    # ------------------------------------------------------------------
    # Internal: scoring and feedback
    # ------------------------------------------------------------------

    async def _score_and_report(self, state: QuizState, ctx: WorkflowContext) -> None:
        q_dicts = [q.model_dump() for q in state.questions]
        result = score_quiz(q_dicts, state.answers)

        overall_pct = result["overall_percentage"]
        passed = result["passed"]
        weak_topics = result.get("weak_topics", [])

        cert_label = state.certification or "unknown"
        metrics.quiz_scores.record(overall_pct, {"certification": cert_label})
        for tb in result.get("topic_breakdown", []):
            metrics.quiz_topic_scores.record(
                tb["percentage"],
                {"topic": tb.get("topic", "unknown"), "certification": cert_label},
            )

        feedback = await generate_feedback_report(self.practice_agent, state, result)
        await emit_response(ctx, self.id, feedback)

        await update_workflow_progress(
            ctx=ctx,
            route="practice",
            active_executor=self.id,
            message="Quiz scored — feedback ready.",
            current_step=1,
            total_steps=1,
            status="completed",
        )

        if passed:
            cert = state.certification
            congrats = (
                f"\n\nCongratulations! You scored **{overall_pct}%** — "
                "that's a passing score!\n\n"
                f"You're ready to schedule your **{cert}** exam. "
                "Book it here: "
                "[Linux Foundation Certification Portal]"
                "(https://training.linuxfoundation.org/)\n\n"
                "Good luck!"
            )
            await emit_response(ctx, self.id, congrats)
        else:
            weak_str = ", ".join(weak_topics) if weak_topics else "all exam domains"
            offer = (
                f"You scored {overall_pct}% — not quite a "
                f"passing score ({PASS_THRESHOLD_PCT}% required).\n\n"
                f"Your weak areas are: **{weak_str}**.\n\n"
                "Would you like me to create a focused study plan "
                "to help you improve on these topics?"
            )
            await ctx.request_info(
                request_data={
                    "type": "study_plan_offer",
                    "prompt": offer,
                    "certification": state.certification,
                },
                response_type=str,
            )

    # ------------------------------------------------------------------
    # Internal: topic fetching
    # ------------------------------------------------------------------

    def _fetch_exam_topics(self, cert: str) -> list[dict]:
        """Get exam topic distribution directly from the local catalog — no LLM needed."""
        import json
        try:
            raw = fetch_exam_study_paths(cert)
            data = json.loads(raw)
            domains = data.get("examDomains", [])
            if domains:
                return [
                    {"name": d["name"], "weight_pct": d.get("exam_weight_pct", 0)}
                    for d in domains
                ]
        except Exception as exc:
            logger.warning("Practice: catalog lookup failed for %s: %s", cert, exc)
        return [{"name": f"{cert} General", "weight_pct": 100}]
