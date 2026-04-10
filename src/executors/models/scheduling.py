"""
K8s Certinator AI — Schedule output data models.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ScheduleWeekItem(BaseModel):
    """A single resource scheduled within a specific week."""

    resource: str = Field(description="Resource title.")
    url: str = Field(description="kubernetes.io URL for the resource.")
    duration_minutes: float = Field(
        description="Duration of the resource in minutes.",
    )
    hours: float = Field(
        description="Duration of the resource in hours (rounded).",
    )
    exam_domain: str = Field(
        description="Exam domain this resource covers.",
    )
    exam_weight_pct: float = Field(
        description="Exam weight percentage for this domain.",
    )
    study_path: str = Field(
        description="Study path this resource belongs to.",
    )


class ScheduleWeek(BaseModel):
    """A single week in the study plan schedule."""

    week: int = Field(description="Week number (1-based).")
    hours: float = Field(
        description="Total study hours for this week.",
    )
    items: list[ScheduleWeekItem] = Field(
        description="Resources scheduled for this week.",
    )


class SkillSummaryItem(BaseModel):
    """Coverage summary for a single exam domain."""

    exam_domain: str = Field(description="Exam domain name.")
    exam_weight_pct: float = Field(
        description="Exam weight percentage for this domain.",
    )
    total_minutes: float = Field(
        description="Total minutes across all resources for this domain.",
    )
    resources_included: int = Field(
        default=0,
        description="Number of resources included in the schedule.",
    )
    resources_skipped: int = Field(
        default=0,
        description="Number of resources skipped due to time constraints.",
    )
    selected_minutes: float = Field(
        default=0.0,
        description="Total minutes for included resources only.",
    )


class SkippedModule(BaseModel):
    """A resource excluded from the schedule due to time."""

    resource: str = Field(description="Resource title.")
    url: str = Field(description="kubernetes.io URL for the resource.")
    duration_minutes: float = Field(
        description="Duration of the resource in minutes.",
    )
    exam_domain: str = Field(
        description="Exam domain this resource covers.",
    )
    exam_weight_pct: float = Field(
        description="Exam weight percentage for this domain.",
    )
    study_path: str = Field(
        description="Study path this resource belongs to.",
    )


class StudyConstraints(BaseModel):
    """Student-provided study schedule constraints."""

    hours_per_week: float = Field(
        default=10.0,
        description="Available study hours per week.",
    )
    total_weeks: int = Field(
        default=8,
        description="Number of weeks until the exam.",
    )
    target_date: str = Field(
        default="",
        description="Target exam date (ISO format), if provided.",
    )


class ScheduleResult(BaseModel):
    """Complete output from the study schedule calculator."""

    total_hours_available: float = Field(
        description="Total hours the student has available.",
    )
    total_hours_planned: float = Field(
        description="Total hours of content selected.",
    )
    total_weeks_needed: int = Field(
        description="Number of weeks the schedule spans.",
    )
    coverage_pct: int = Field(
        description="Percentage of total resources included in the plan.",
    )
    skill_summary: list[SkillSummaryItem] = Field(
        description="Coverage summary grouped by exam domain.",
    )
    weekly_plan: list[ScheduleWeek] = Field(
        description="Week-by-week schedule with resource assignments.",
    )
    skipped_modules: list[SkippedModule] = Field(
        default_factory=list,
        description="Resources excluded to fit the time budget.",
    )
    notes: list[str] = Field(
        default_factory=list,
        description="Scheduling notes and recommendations.",
    )
