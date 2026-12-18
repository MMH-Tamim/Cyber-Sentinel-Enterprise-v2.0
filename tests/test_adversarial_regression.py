"""Black-box regressions for the 21 adversarial sequence cases in v2.0."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cyber_sentinel.analyzer import analyze_posts

DATASET = Path(__file__).resolve().parents[1] / "datasets" / "adversarial_v2.0.json"
CASES = json.loads(DATASET.read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_adversarial_sequence_has_expected_evidence_linked_finding(case: dict) -> None:
    result = analyze_posts(case["drafts"])
    expected_codes = [case["expected_code"], *case.get("also_expected_codes", [])]
    valid_ids = {post["id"] for post in case["drafts"]}
    for expected_code in expected_codes:
        matching = [finding for finding in result["findings"] if finding["code"] == expected_code]
        assert matching, (
            f"{case['id']} expected {expected_code}; got "
            f"{[finding['code'] for finding in result['findings']]}"
        )
        for finding in matching:
            support = finding["supporting_post_ids"]
            assert support, f"{case['id']} finding has no supporting posts"
            assert set(support) <= valid_ids, f"{case['id']} finding references a post outside the input"
            assert len(support) == len(set(support)), f"{case['id']} finding repeats a supporting post ID"
            assert finding["supporting_post_count"] == len(support)
            if case.get("expected_supporting_post_ids"):
                assert set(support) == set(case["expected_supporting_post_ids"]), case["id"]


def test_all_adversarial_supporting_posts_receive_a_recommendation_or_manual_review() -> None:
    for case in CASES:
        result = analyze_posts(case["drafts"])
        expected_codes = [case["expected_code"], *case.get("also_expected_codes", [])]
        recommendations = {item["post_id"]: item for item in result["recommendations"]}
        for code in expected_codes:
            expected = next(f for f in result["findings"] if f["code"] == code)
            for post_id in expected["supporting_post_ids"]:
                assert post_id in recommendations, f"{case['id']} {code} missing recommendation/review for {post_id}"
                item = recommendations[post_id]
                assert item["status"] in {"suggestion_generated", "manual_review_required"}
                if item["status"] == "suggestion_generated":
                    assert not item["residual_sensitive_patterns"], f"{case['id']} {code} accepted a rewrite with residual patterns"


def test_exact_adversarial_dataset_contains_all_twenty_one_cases() -> None:
    assert [case["id"] for case in CASES] == [f"T{i:02d}" for i in range(1, 22)]
