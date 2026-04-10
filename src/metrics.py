"""
K8s Certinator AI — Custom OpenTelemetry Metrics

Defines all custom OTel metric instruments for quality signals.
"""

from __future__ import annotations

from opentelemetry import metrics

_meter = metrics.get_meter("k8s_certinator_ai", "1.0.0")

# ---------------------------------------------------------------------------
# Critic quality signals
# ---------------------------------------------------------------------------

critic_verdicts = _meter.create_counter(
    name="k8s_certinator.critic.verdicts",
    description=(
        "Critic PASS/FAIL verdicts by content type. "
        "Attributes: verdict, content_type, auto_approved."
    ),
    unit="1",
)

# ---------------------------------------------------------------------------
# Coordinator routing
# ---------------------------------------------------------------------------

routing_decisions = _meter.create_counter(
    name="k8s_certinator.coordinator.routing_decisions",
    description="Coordinator routing decisions by route. Attributes: route.",
    unit="1",
)

# ---------------------------------------------------------------------------
# Quiz scoring
# ---------------------------------------------------------------------------

quiz_scores = _meter.create_histogram(
    name="k8s_certinator.quiz.score_pct",
    description="Overall quiz score percentage (0–100). Attributes: certification.",
    unit="%",
)

quiz_topic_scores = _meter.create_histogram(
    name="k8s_certinator.quiz.topic_score_pct",
    description="Per-topic quiz score percentage (0–100). Attributes: topic, certification.",
    unit="%",
)

# ---------------------------------------------------------------------------
# HITL offer tracking
# ---------------------------------------------------------------------------

hitl_study_plan_offers = _meter.create_counter(
    name="k8s_certinator.hitl.study_plan_offers",
    description="Student responses to the post-quiz study plan offer. Attributes: accepted.",
    unit="1",
)

hitl_practice_offers = _meter.create_counter(
    name="k8s_certinator.hitl.practice_offers",
    description="Student responses to the post-study-plan practice offer. Attributes: accepted.",
    unit="1",
)

# ---------------------------------------------------------------------------
# MCP / external calls
# ---------------------------------------------------------------------------

mcp_calls = _meter.create_counter(
    name="k8s_certinator.mcp.calls",
    description="External MCP/docs call outcomes. Attributes: executor, status.",
    unit="1",
)

mcp_unavailable_events = _meter.create_counter(
    name="k8s_certinator.mcp.unavailable_events",
    description="MCP server unavailability events. Attributes: executor, degraded.",
    unit="1",
)
