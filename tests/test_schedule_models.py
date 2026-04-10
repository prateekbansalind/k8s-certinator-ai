"""Tests for schedule Pydantic models and compute_schedule()."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from executors.models import (
    ScheduleResult,
    ScheduleWeek,
    ScheduleWeekItem,
    SkillSummaryItem,
    SkippedModule,
    StudyConstraints,
)
from tools.schedule import compute_schedule, schedule_study_plan

# ── Fixtures ────────────────────────────────────────────────────────


def _sample_study_paths() -> list[dict]:
    """Return a minimal study path list for testing (k8s resource structure)."""
    return [
        {
            "title": "Cluster Architecture, Installation & Configuration",
            "url": "https://kubernetes.io/docs/",
            "duration_minutes": 90,
            "resource_count": 2,
            "resources": [
                {
                    "title": "Kubernetes Components",
                    "url": "https://kubernetes.io/docs/concepts/overview/components/",
                    "duration_minutes": 20,
                    "resource_type": "concept",
                    "exam_domain": "Cluster Architecture, Installation & Configuration",
                    "exam_weight_pct": 25.0,
                },
                {
                    "title": "Installing kubeadm",
                    "url": "https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/",
                    "duration_minutes": 30,
                    "resource_type": "task",
                    "exam_domain": "Cluster Architecture, Installation & Configuration",
                    "exam_weight_pct": 25.0,
                },
            ],
        },
        {
            "title": "Troubleshooting",
            "url": "https://kubernetes.io/docs/tasks/debug/",
            "duration_minutes": 40,
            "resource_count": 1,
            "resources": [
                {
                    "title": "Troubleshoot Applications",
                    "url": "https://kubernetes.io/docs/tasks/debug/debug-application/",
                    "duration_minutes": 40,
                    "resource_type": "task",
                    "exam_domain": "Troubleshooting",
                    "exam_weight_pct": 30.0,
                },
            ],
        },
    ]


# ── Model Validation Tests ──────────────────────────────────────────


class TestScheduleWeekItem:
    """ScheduleWeekItem model validation."""

    def test_valid_item(self) -> None:
        """Create a valid ScheduleWeekItem."""
        item = ScheduleWeekItem(
            resource="Kubernetes Components",
            url="https://kubernetes.io/docs/concepts/overview/components/",
            duration_minutes=20.0,
            hours=0.33,
            exam_domain="Cluster Architecture, Installation & Configuration",
            exam_weight_pct=25.0,
            study_path="Cluster Architecture, Installation & Configuration",
        )
        assert item.resource == "Kubernetes Components"
        assert item.hours == 0.33


class TestScheduleWeek:
    """ScheduleWeek model validation."""

    def test_valid_week(self) -> None:
        """Create a valid ScheduleWeek with items."""
        week = ScheduleWeek(
            week=1,
            hours=1.5,
            items=[
                ScheduleWeekItem(
                    resource="Kubernetes Components",
                    url="https://kubernetes.io/docs/",
                    duration_minutes=20.0,
                    hours=0.33,
                    exam_domain="Cluster Architecture",
                    exam_weight_pct=25.0,
                    study_path="CKA Cluster Architecture",
                ),
            ],
        )
        assert week.week == 1
        assert len(week.items) == 1


class TestSkillSummaryItem:
    """SkillSummaryItem model validation."""

    def test_defaults(self) -> None:
        """Fields with defaults should initialise correctly."""
        item = SkillSummaryItem(
            exam_domain="Troubleshooting",
            exam_weight_pct=30.0,
            total_minutes=120.0,
        )
        assert item.resources_included == 0
        assert item.resources_skipped == 0
        assert item.selected_minutes == 0.0


class TestSkippedModule:
    """SkippedModule model validation."""

    def test_valid_skipped_module(self) -> None:
        """Create a valid SkippedModule."""
        mod = SkippedModule(
            resource="Troubleshoot Applications",
            url="https://kubernetes.io/docs/tasks/debug/debug-application/",
            duration_minutes=40.0,
            exam_domain="Troubleshooting",
            exam_weight_pct=30.0,
            study_path="Troubleshooting",
        )
        assert mod.resource == "Troubleshoot Applications"
        assert mod.exam_domain == "Troubleshooting"


class TestScheduleResult:
    """ScheduleResult model validation."""

    def test_model_dump_json_round_trip(self) -> None:
        """Serialise and deserialise via JSON."""
        result = ScheduleResult(
            total_hours_available=48.0,
            total_hours_planned=2.5,
            total_weeks_needed=1,
            coverage_pct=100,
            skill_summary=[],
            weekly_plan=[],
            skipped_modules=[],
            notes=["All good"],
        )
        json_str = result.model_dump_json()
        restored = ScheduleResult.model_validate_json(json_str)
        assert restored.total_hours_available == 48.0
        assert restored.notes == ["All good"]

    def test_defaults(self) -> None:
        """Optional lists should default to empty."""
        result = ScheduleResult(
            total_hours_available=10.0,
            total_hours_planned=5.0,
            total_weeks_needed=1,
            coverage_pct=100,
            skill_summary=[],
            weekly_plan=[],
        )
        assert result.skipped_modules == []
        assert result.notes == []


class TestStudyConstraints:
    """StudyConstraints model validation."""

    def test_defaults(self) -> None:
        """Default constraints should be sensible."""
        c = StudyConstraints()
        assert c.hours_per_week == 10.0
        assert c.total_weeks == 8
        assert c.target_date == ""

    def test_custom_values(self) -> None:
        """Custom constraint values should be stored."""
        c = StudyConstraints(
            hours_per_week=6.0,
            total_weeks=4,
            target_date="2025-06-01",
        )
        assert c.hours_per_week == 6.0
        assert c.total_weeks == 4
        assert c.target_date == "2025-06-01"


# ── compute_schedule() Tests ────────────────────────────────────────


class TestComputeSchedule:
    """Integration tests for the compute_schedule function."""

    def test_returns_schedule_result(self) -> None:
        """compute_schedule should return a ScheduleResult."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=6.0,
            total_weeks=8,
        )
        assert isinstance(result, ScheduleResult)

    def test_all_resources_included_when_budget_allows(self) -> None:
        """With enough budget, all resources are included."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=6.0,
            total_weeks=8,
        )
        assert result.coverage_pct == 100
        assert result.skipped_modules == []
        total_items = sum(len(w.items) for w in result.weekly_plan)
        assert total_items == 3  # 3 resources total

    def test_skill_summary_covers_all_domains(self) -> None:
        """Skill summary should include all exam domains."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=6.0,
            total_weeks=8,
        )
        domains = {s.exam_domain for s in result.skill_summary}
        assert "Cluster Architecture, Installation & Configuration" in domains
        assert "Troubleshooting" in domains

    def test_hours_planned_matches_resources(self) -> None:
        """Planned hours should equal sum of resource durations."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=6.0,
            total_weeks=8,
        )
        expected_hours = round((20 + 30 + 40) / 60, 1)
        assert result.total_hours_planned == expected_hours

    def test_tight_budget_skips_resources(self) -> None:
        """With tight deadline, excess resources are skipped."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=0.2,  # 12 minutes/week
            total_weeks=1,  # only 12 min total
        )
        assert len(result.skipped_modules) > 0
        assert result.coverage_pct < 100

    def test_weekly_plan_hours_consistent(self) -> None:
        """Sum of weekly hours should match total planned."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=6.0,
            total_weeks=8,
        )
        weekly_total = sum(w.hours for w in result.weekly_plan)
        assert abs(weekly_total - result.total_hours_planned) < 0.1

    def test_empty_paths_produces_empty_schedule(self) -> None:
        """Empty input produces an empty schedule."""
        result = compute_schedule(
            study_paths=[],
            hours_per_week=6.0,
            total_weeks=8,
        )
        assert result.weekly_plan == []
        assert result.total_hours_planned == 0

    def test_skipped_modules_are_typed(self) -> None:
        """Skipped modules should be SkippedModule instances."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=0.2,
            total_weeks=1,
        )
        for mod in result.skipped_modules:
            assert isinstance(mod, SkippedModule)
            assert mod.resource  # non-empty
            assert mod.study_path  # non-empty

    def test_notes_always_present(self) -> None:
        """Schedule result should always include notes."""
        result = compute_schedule(
            study_paths=_sample_study_paths(),
            hours_per_week=6.0,
            total_weeks=8,
        )
        assert len(result.notes) >= 1


# ── schedule_study_plan() @ai_function wrapper ──────────────────────


class TestScheduleStudyPlanWrapper:
    """Tests for the @ai_function JSON wrapper."""

    def test_returns_valid_json(self) -> None:
        """Wrapper should return valid JSON string."""
        paths_json = json.dumps(_sample_study_paths())
        result_json = schedule_study_plan(
            study_paths=paths_json,
            hours_per_week=6.0,
            total_weeks=8,
        )
        parsed = json.loads(result_json)
        assert "total_hours_planned" in parsed
        assert "weekly_plan" in parsed

    def test_invalid_json_raises(self) -> None:
        """Invalid JSON input should raise an exception."""
        with pytest.raises(Exception):
            schedule_study_plan(
                study_paths="not valid json",
                hours_per_week=6.0,
                total_weeks=8,
            )

    def test_output_matches_schedule_result_schema(self) -> None:
        """Wrapper JSON should be parseable as ScheduleResult."""
        paths_json = json.dumps(_sample_study_paths())
        result_json = schedule_study_plan(
            study_paths=paths_json,
            hours_per_week=6.0,
            total_weeks=8,
        )
        result = ScheduleResult.model_validate_json(result_json)
        assert result.coverage_pct == 100
        assert len(result.weekly_plan) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
