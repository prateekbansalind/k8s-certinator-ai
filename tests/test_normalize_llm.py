"""Test _normalize_llm_keys and model parsing with LLM output variations."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from executors.learning_path_fetcher_executor import LearningPathFetcherExecutor
from executors.models import LearningPathFetcherResponse


def _make_study_path(domain: str, weight: float) -> dict:
    """Return a minimal study path dict for testing."""
    return {
        "title": domain,
        "url": "https://kubernetes.io/docs/",
        "duration_minutes": 30,
        "resource_count": 1,
        "resources": [
            {
                "title": f"{domain} intro",
                "url": "https://kubernetes.io/docs/concepts/",
                "duration_minutes": 30,
                "resource_type": "concept",
                "exam_domain": domain,
                "exam_weight_pct": weight,
            }
        ],
    }


def test_normalize_exam_code_snake_case():
    """LLM uses 'exam_code' (snake_case) — should be normalised to 'examCode'."""
    data = {
        "exam_code": "CKA",
        "examDomains": [
            {"name": "Cluster Architecture", "exam_weight_pct": 25.0},
        ],
        "studyPaths": [_make_study_path("Cluster Architecture", 25.0)],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
    assert "examCode" in normalised
    assert "exam_code" not in normalised

    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_code == "CKA"


def test_normalize_study_paths_snake_case():
    """LLM uses 'study_paths' (snake_case) — should be normalised to 'studyPaths'."""
    data = {
        "examCode": "CKAD",
        "examDomains": [
            {"name": "Application Design and Build", "exam_weight_pct": 20.0},
        ],
        "study_paths": [_make_study_path("Application Design and Build", 20.0)],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
    assert "studyPaths" in normalised
    assert "study_paths" not in normalised

    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_code == "CKAD"
    assert len(parsed.study_paths) == 1


def test_normalize_exam_domains_snake_case():
    """LLM uses 'exam_domains' (snake_case) — should be normalised to 'examDomains'."""
    data = {
        "examCode": "CKS",
        "exam_domains": [
            {"name": "Cluster Hardening", "exam_weight_pct": 15.0},
        ],
        "studyPaths": [_make_study_path("Cluster Hardening", 15.0)],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
    assert "examDomains" in normalised
    assert "exam_domains" not in normalised

    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_code == "CKS"
    assert len(parsed.exam_domains) == 1


def test_normalize_domain_name_from_name():
    """LLM uses 'name' inside domain items — should be normalised to 'domain_name'."""
    data = {
        "examCode": "CKA",
        "examDomains": [
            {"name": "Cluster Architecture", "exam_weight_pct": 25.0},
            {"name": "Troubleshooting", "exam_weight_pct": 30.0},
        ],
        "studyPaths": [
            _make_study_path("Cluster Architecture", 25.0),
            _make_study_path("Troubleshooting", 30.0),
        ],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)

    for domain_item in normalised["examDomains"]:
        assert "domain_name" in domain_item
        assert "name" not in domain_item

    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_domains[0].domain_name == "Cluster Architecture"
    assert parsed.exam_domains[1].domain_name == "Troubleshooting"


def test_already_correct_keys():
    """LLM uses correct camelCase keys with domain_name — no change needed."""
    data = {
        "examCode": "CKA",
        "examDomains": [
            {"domain_name": "Cluster Architecture", "exam_weight_pct": 25.0},
        ],
        "studyPaths": [_make_study_path("Cluster Architecture", 25.0)],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_domains[0].domain_name == "Cluster Architecture"


def test_no_exam_domains_defaults_to_empty():
    """LLM omits examDomains entirely — should default to empty list."""
    data = {
        "examCode": "CKAD",
        "studyPaths": [_make_study_path("Application Design and Build", 20.0)],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_domains == []
    assert len(parsed.study_paths) == 1


def test_extra_fields_ignored():
    """LLM adds extra fields — they should be ignored (not cause errors)."""
    data = {
        "examCode": "CKA",
        "certification": "CKA",
        "examDomains": [
            {
                "name": "Cluster Architecture",
                "exam_weight_pct": 25.0,
                "extra_field": True,
            }
        ],
        "studyPaths": [
            {
                **_make_study_path("Cluster Architecture", 25.0),
                "id": "cka-arch",
            }
        ],
    }
    normalised = LearningPathFetcherExecutor._normalize_llm_keys(data)
    parsed = LearningPathFetcherResponse.model_validate(normalised)
    assert parsed.exam_code == "CKA"
    assert parsed.exam_domains[0].domain_name == "Cluster Architecture"


if __name__ == "__main__":
    test_normalize_exam_code_snake_case()
    print("PASS: test_normalize_exam_code_snake_case")
    test_normalize_study_paths_snake_case()
    print("PASS: test_normalize_study_paths_snake_case")
    test_normalize_exam_domains_snake_case()
    print("PASS: test_normalize_exam_domains_snake_case")
    test_normalize_domain_name_from_name()
    print("PASS: test_normalize_domain_name_from_name")
    test_already_correct_keys()
    print("PASS: test_already_correct_keys")
    test_no_exam_domains_defaults_to_empty()
    print("PASS: test_no_exam_domains_defaults_to_empty")
    test_extra_fields_ignored()
    print("PASS: test_extra_fields_ignored")
    print("\nAll tests PASSED")
