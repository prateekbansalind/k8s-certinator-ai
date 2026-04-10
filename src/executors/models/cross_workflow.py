"""
K8s Certinator AI — Cross-workflow routing data models.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from .routing import RoutingDecision


class RevisionRequest(BaseModel):
    """Feedback from the Critic, sent back to a specialist for revision."""

    original_decision: RoutingDecision = Field(
        description="Original routing decision for context.",
    )
    previous_content: str = Field(
        description="The content that failed validation.",
    )
    feedback: list[str] = Field(
        default_factory=list,
        description="Combined issues and suggestions from the Critic.",
    )
    iteration: int = Field(
        description="Current iteration number (already incremented).",
    )
    source_executor_id: str = Field(
        description="ID of the handler that should revise.",
    )


class StudyPlanFromQuizRequest(BaseModel):
    """Routes from a failed quiz to the study plan pipeline."""

    certification: str = Field(
        description="Exam code (e.g. CKA, CKAD, CKS).",
    )
    weak_topics: list[str] = Field(
        description="Domains the student struggled with.",
    )
    quiz_score: int = Field(
        description="Overall quiz score percentage.",
    )
    original_decision: RoutingDecision = Field(
        description="Routing decision for the study plan pipeline.",
    )


class ApprovedStudyPlanOutput(BaseModel):
    """Critic-approved study plan forwarded to PostStudyPlanExecutor."""

    content: str = Field(
        description="The approved study plan text.",
    )
    certification: str = Field(
        description="Exam code (e.g. CKA, CKAD, CKS).",
    )
    original_decision: RoutingDecision = Field(
        description="Original routing decision for context.",
    )
