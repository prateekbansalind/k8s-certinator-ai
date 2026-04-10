"""
K8s Certinator AI — Practice Quiz Scoring Tool

Deterministic scoring for Kubernetes MCQ practice quizzes.
"""

from __future__ import annotations

import json
import logging
import re

from executors.models import PracticeQuestion, RoutingDecision

logger = logging.getLogger(__name__)

PASS_THRESHOLD_PCT = 70


def score_quiz(questions: list[dict], answers: list[str]) -> dict:
    """Score student answers against practice questions."""
    total = len(questions)
    correct = 0
    topic_scores: dict[str, dict[str, int]] = {}
    question_results: list[dict] = []

    for i, question in enumerate(questions):
        user_answer = answers[i].strip().upper() if i < len(answers) else ""
        correct_answer = question.get("correct_answer", "").strip().upper()
        topic = question.get("topic", "Unknown")

        if topic not in topic_scores:
            topic_scores[topic] = {"correct": 0, "total": 0}
        topic_scores[topic]["total"] += 1

        is_correct = user_answer == correct_answer
        if is_correct:
            correct += 1
            topic_scores[topic]["correct"] += 1

        question_results.append(
            {
                "question_number": question.get("question_number", i + 1),
                "is_correct": is_correct,
                "user_answer": user_answer,
                "correct_answer": correct_answer,
                "topic": topic,
            }
        )

    overall_pct = round((correct / total) * 100) if total > 0 else 0
    topic_breakdown: list[dict] = []
    weak_topics: list[str] = []

    for topic, scores in topic_scores.items():
        pct = (
            round((scores["correct"] / scores["total"]) * 100)
            if scores["total"] > 0
            else 0
        )
        topic_breakdown.append(
            {
                "topic": topic,
                "correct": scores["correct"],
                "total": scores["total"],
                "percentage": pct,
            }
        )
        if pct < PASS_THRESHOLD_PCT:
            weak_topics.append(topic)

    return {
        "total_questions": total,
        "correct_answers": correct,
        "overall_percentage": overall_pct,
        "passed": overall_pct >= PASS_THRESHOLD_PCT,
        "topic_breakdown": topic_breakdown,
        "weak_topics": weak_topics,
        "question_results": question_results,
    }


def validate_questions(
    questions: list[dict],
    expected_topics: list[str],
    expected_count: int,
) -> list[str]:
    """Validate practice questions for structural correctness."""
    violations: list[str] = []
    valid_letters = {"A", "B", "C", "D"}

    if len(questions) != expected_count:
        violations.append(
            f"Expected {expected_count} questions but received {len(questions)}."
        )

    seen_texts: set[str] = set()
    covered_topics: set[str] = set()

    for idx, q in enumerate(questions):
        num = q.get("question_number", idx + 1)
        options: dict = q.get("options", {})
        correct: str = str(q.get("correct_answer", "")).strip().upper()
        text: str = q.get("question_text", "").strip()
        topic: str = q.get("topic", "").strip()

        option_keys = {k.strip().upper() for k in options.keys()}
        if option_keys != valid_letters:
            missing = valid_letters - option_keys
            extra = option_keys - valid_letters
            msg = f"Q{num}: options keys are invalid."
            if missing:
                msg += f" Missing: {sorted(missing)}."
            if extra:
                msg += f" Unexpected: {sorted(extra)}."
            violations.append(msg)

        option_values = [str(v).strip() for v in options.values()]
        if len(set(option_values)) < len(option_values):
            violations.append(f"Q{num}: duplicate option values detected.")

        if correct not in valid_letters:
            violations.append(
                f"Q{num}: correct_answer '{correct}' is not one of A, B, C, D."
            )

        normalised_text = text.lower()
        if normalised_text in seen_texts:
            violations.append(f"Q{num}: duplicate question text detected.")
        else:
            seen_texts.add(normalised_text)

        if topic:
            covered_topics.add(topic)

    for expected_topic in expected_topics:
        matched = any(
            expected_topic.lower() in covered.lower()
            or covered.lower() in expected_topic.lower()
            for covered in covered_topics
        )
        if not matched:
            violations.append(
                f"No question covers expected domain '{expected_topic}'."
            )

    return violations


def parse_questions(raw_text: str) -> list[PracticeQuestion]:
    """Parse JSON question array from agent output."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        cleaned = "\n".join(lines)

    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)

    try:
        data = json.loads(cleaned)
        if isinstance(data, list):
            return [PracticeQuestion.model_validate(item) for item in data]
    except (json.JSONDecodeError, Exception) as exc:
        logger.warning("Failed to parse practice questions JSON: %s", exc)
    return []


def parse_answer_payload(raw: str, total_questions: int) -> dict[str, str]:
    """Parse answer payload from the frontend."""
    raw = raw.strip()

    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            answers = parsed.get("answers", parsed)
            if isinstance(answers, dict):
                return {str(k): str(v).strip().upper() for k, v in answers.items()}
    except (json.JSONDecodeError, ValueError):
        pass

    normalised = raw.strip().upper()
    if normalised in ("A", "B", "C", "D"):
        return {"1": normalised}

    match = re.search(r"\b([A-D])\b", raw.upper())
    if match:
        return {"1": match.group(1)}

    return {}


def extract_question_count(decision: RoutingDecision, default: int = 10) -> int:
    """Extract requested question count from user intent.

    Recognises patterns like:
      - "5 questions" / "5 mcqs"          (number before keyword)
      - "generate 5" / "give me 3"        (number after verb, no keyword needed)
      - "only 1" / "just 10"              (preceded by qualifier)
    """
    text = f"{decision.task} {decision.context}".lower()
    # Primary: number immediately before a question-related keyword
    match = re.search(r"\b(\d+)\s*(?:questions?|qs?|mcq|mcqs?)\b", text)
    if match:
        return max(1, min(50, int(match.group(1))))
    # Fallback: number following a verb or qualifier that implies count
    match = re.search(
        r"(?:generate|give\s+me|create|make|only|just|quiz\s+me\s+(?:on\s+)?with)\s+(\d+)\b",
        text,
    )
    if match:
        return max(1, min(50, int(match.group(1))))
    return default
