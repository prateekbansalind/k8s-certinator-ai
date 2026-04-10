"""
K8s Certinator AI — Exam Topic Utilities
"""

from __future__ import annotations

from typing import Any

from executors.models import LearningPathFetcherResponse


def extract_topic_distribution(response: Any) -> list[dict]:
    """Extract topic names and exam weights from a structured response."""
    from executors.learning_path_fetcher_executor import LearningPathFetcherExecutor

    parsed = LearningPathFetcherExecutor._parse_response_value(response)
    structured = parsed if parsed is not None else getattr(response, "value", None)

    if isinstance(structured, dict):
        try:
            structured = LearningPathFetcherResponse.model_validate(structured)
        except Exception:
            return []

    if not isinstance(structured, LearningPathFetcherResponse):
        return []

    paths = structured.study_paths
    if not paths:
        return []

    domain_weights: dict[str, float] = {}
    for path in paths:
        for resource in path.resources:
            domain = resource.exam_domain
            if domain and domain not in domain_weights:
                domain_weights[domain] = resource.exam_weight_pct

    has_weights = any(w > 0 for w in domain_weights.values())

    if has_weights and domain_weights:
        total_weight = sum(domain_weights.values()) or 1
        return [
            {
                "name": domain,
                "weight_pct": max(round(weight / total_weight * 100), 1),
            }
            for domain, weight in domain_weights.items()
        ]

    # Fallback: derive weights from durations
    total_minutes = sum(p.duration_minutes for p in paths) or 1
    result: list[dict] = []
    cumulative = 0
    for i, path in enumerate(paths):
        if i == len(paths) - 1:
            pct = 100 - cumulative
        else:
            pct = round(path.duration_minutes / total_minutes * 100)
            cumulative += pct
        result.append({"name": path.title, "weight_pct": max(pct, 1)})
    return result
