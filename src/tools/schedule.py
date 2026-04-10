"""
K8s Certinator AI — Study Schedule Calculator Tool

Computes a week-by-week study schedule from Kubernetes study paths and
student availability. Adapted for Kubernetes exam domain structure.
"""

from __future__ import annotations

import json
from typing import Annotated

from agent_framework import ai_function

from executors.models import (
    ScheduleResult,
    ScheduleWeek,
    ScheduleWeekItem,
    SkillSummaryItem,
    SkippedModule,
)


@ai_function(
    name="schedule_study_plan",
    description=(
        "Compute a week-by-week study schedule given a list of Kubernetes study "
        "paths (each with resources and their durations in minutes) and the "
        "student's available hours. Returns a JSON object with the full plan "
        "organised by exam domain, coverage stats, and notes."
    ),
)
def schedule_study_plan(
    study_paths: Annotated[
        str,
        (
            "JSON array of study path objects. Each object must have: "
            "title (str), url (str), duration_minutes (number), "
            "resource_count (int), resources (array of "
            "{title: str, url: str, duration_minutes: number, "
            "resource_type: str, exam_domain: str, exam_weight_pct: number}). "
        ),
    ],
    hours_per_week: Annotated[
        float,
        "Number of study hours the student has available per week.",
    ],
    total_weeks: Annotated[
        int,
        "Number of weeks the student has to prepare.",
    ],
) -> str:
    """Compute and return the study schedule as a JSON string."""
    paths_data: list[dict] = json.loads(study_paths)
    minutes_per_week = hours_per_week * 60
    total_minutes_budget = minutes_per_week * total_weeks

    # Flatten all resources sorted by exam domain weight (descending)
    all_resources: list[dict] = []
    for path in paths_data:
        path_title = path.get("title", "")
        for res in path.get("resources", []):
            all_resources.append({**res, "study_path": path_title})

    all_resources.sort(
        key=lambda r: r.get("exam_weight_pct", 0),
        reverse=True,
    )

    # Greedy scheduling within time budget
    selected: list[dict] = []
    skipped: list[dict] = []
    total_planned_minutes = 0.0

    for res in all_resources:
        dur = res.get("duration_minutes", 0)
        if total_planned_minutes + dur <= total_minutes_budget:
            selected.append(res)
            total_planned_minutes += dur
        else:
            skipped.append(res)

    # Build weekly plan
    weekly_plan: list[ScheduleWeek] = []
    week_number = 1
    current_week_minutes = 0.0
    current_week_items: list[ScheduleWeekItem] = []

    for res in selected:
        dur = res.get("duration_minutes", 0)
        if current_week_minutes + dur > minutes_per_week and current_week_items:
            weekly_plan.append(
                ScheduleWeek(
                    week=week_number,
                    hours=round(current_week_minutes / 60, 1),
                    items=current_week_items,
                )
            )
            week_number += 1
            current_week_minutes = 0.0
            current_week_items = []

        current_week_items.append(
            ScheduleWeekItem(
                resource=res.get("title", ""),
                url=res.get("url", ""),
                duration_minutes=dur,
                hours=round(dur / 60, 2),
                exam_domain=res.get("exam_domain", ""),
                exam_weight_pct=res.get("exam_weight_pct", 0),
                study_path=res.get("study_path", ""),
            )
        )
        current_week_minutes += dur

    if current_week_items:
        weekly_plan.append(
            ScheduleWeek(
                week=week_number,
                hours=round(current_week_minutes / 60, 1),
                items=current_week_items,
            )
        )

    # Domain summary
    domain_stats: dict[str, dict] = {}
    for res in all_resources:
        domain = res.get("exam_domain", "Unknown")
        if domain not in domain_stats:
            domain_stats[domain] = {
                "exam_weight_pct": res.get("exam_weight_pct", 0),
                "total_minutes": 0.0,
                "selected_minutes": 0.0,
                "included": 0,
                "skipped": 0,
            }
        domain_stats[domain]["total_minutes"] += res.get("duration_minutes", 0)

    for res in selected:
        domain = res.get("exam_domain", "Unknown")
        if domain in domain_stats:
            domain_stats[domain]["selected_minutes"] += res.get("duration_minutes", 0)
            domain_stats[domain]["included"] += 1

    for res in skipped:
        domain = res.get("exam_domain", "Unknown")
        if domain in domain_stats:
            domain_stats[domain]["skipped"] += 1

    skill_summary = [
        SkillSummaryItem(
            exam_domain=domain,
            exam_weight_pct=stats["exam_weight_pct"],
            total_minutes=stats["total_minutes"],
            resources_included=stats["included"],
            resources_skipped=stats["skipped"],
            selected_minutes=stats["selected_minutes"],
        )
        for domain, stats in domain_stats.items()
    ]

    total_resources = len(all_resources)
    coverage_pct = (
        round(len(selected) / total_resources * 100) if total_resources > 0 else 100
    )

    notes: list[str] = []
    if skipped:
        notes.append(
            f"{len(skipped)} resource(s) were excluded to fit within your time budget."
        )
    notes.append(
        "Practice with Killer.sh mock exams is strongly recommended for CKA/CKAD/CKS."
    )
    notes.append(
        "Set up a hands-on lab environment (minikube, kind, or kubeadm) for practical exercises."
    )

    result = ScheduleResult(
        total_hours_available=round(total_minutes_budget / 60, 1),
        total_hours_planned=round(total_planned_minutes / 60, 1),
        total_weeks_needed=len(weekly_plan),
        coverage_pct=coverage_pct,
        skill_summary=skill_summary,
        weekly_plan=weekly_plan,
        skipped_modules=[
            SkippedModule(
                resource=r.get("title", ""),
                url=r.get("url", ""),
                duration_minutes=r.get("duration_minutes", 0),
                exam_domain=r.get("exam_domain", ""),
                exam_weight_pct=r.get("exam_weight_pct", 0),
                study_path=r.get("study_path", ""),
            )
            for r in skipped
        ],
        notes=notes,
    )

    return result.model_dump_json()


def compute_schedule(
    study_paths: list[dict],
    hours_per_week: float,
    total_weeks: int,
) -> ScheduleResult:
    """Convenience wrapper for direct Python calls (non-tool usage)."""
    raw = schedule_study_plan(
        study_paths=json.dumps(study_paths),
        hours_per_week=hours_per_week,
        total_weeks=total_weeks,
    )
    return ScheduleResult.model_validate_json(raw)
