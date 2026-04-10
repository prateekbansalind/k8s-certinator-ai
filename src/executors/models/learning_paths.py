"""
K8s Certinator AI — Learning path data models.

Typed schemas mirroring the Kubernetes documentation hierarchy:
Certification → Exam Domains → Topics → Study Resources.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .routing import RoutingDecision


class StudyResource(BaseModel):
    """A single Kubernetes study resource (doc page, tutorial, task)."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(description="Title of the resource.")
    url: str = Field(description="kubernetes.io or CNCF URL for the resource.")
    duration_minutes: float = Field(
        description="Estimated reading/study time in minutes.",
    )
    resource_type: str = Field(
        default="documentation",
        description="Type: documentation, tutorial, task, concept, reference.",
    )
    exam_domain: str = Field(
        description="Exam domain this resource maps to.",
    )
    exam_weight_pct: float = Field(
        description="Exam domain weight percentage.",
    )


class ExamDomain(BaseModel):
    """An exam domain/competency area with its weight percentage."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    domain_name: str = Field(
        alias="name",
        description="Name of the exam domain.",
    )
    exam_weight_pct: float = Field(
        description="Exam weight percentage for this domain.",
    )


class StudyPath(BaseModel):
    """A logical study path grouping resources for a certification domain."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(description="Title of the study path (domain name).")
    url: str = Field(description="Primary kubernetes.io URL for this domain.")
    duration_minutes: float = Field(
        description="Total estimated study time in minutes.",
    )
    resource_count: int = Field(
        description="Number of resources in this study path.",
    )
    resources: list[StudyResource] = Field(
        description="Resources that compose this study path.",
    )


class LearningPathFetcherResponse(BaseModel):
    """Structured response schema for K8sLearningPathFetcher agent output."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    exam_code: str = Field(
        alias="examCode",
        description="Exam code such as CKA, CKAD, or CKS.",
    )
    exam_domains: list[ExamDomain] = Field(
        default_factory=list,
        alias="examDomains",
        description="Exam domains with their weight percentages.",
    )
    study_paths: list[StudyPath] = Field(
        alias="studyPaths",
        description="Official Kubernetes study paths for this certification.",
    )


class LearningPathsData(BaseModel):
    """Structured output from LearningPathFetcherExecutor."""

    certification: str = Field(description="Exam code such as CKA, CKAD, or CKS.")
    exam_domains: list[dict] = Field(
        default_factory=list,
        description=(
            "Exam domains with weight percentages. "
            "Each element has: domain_name, exam_weight_pct."
        ),
    )
    study_paths: list[dict] = Field(
        description=(
            "Full study paths JSON array. Each element has: title, url, "
            "duration_minutes, resource_count, resources "
            "(list of {title, url, duration_minutes, resource_type, "
            "exam_domain, exam_weight_pct})."
        ),
    )
    original_decision: RoutingDecision = Field(
        description="Original routing decision preserved for downstream handlers.",
    )
