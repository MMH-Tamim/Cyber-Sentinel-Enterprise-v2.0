"""Black-box regression coverage for high-difficulty v2.0 multi-post sequences."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cyber_sentinel.analyzer import analyze_posts

DATASET = Path(__file__).parents[1] / "datasets" / "ultra_adversarial_v2.0.json"
CASES = json.loads(DATASET.read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[item["id"] for item in CASES])
def test_ultra_adversarial_cases(case: dict) -> None:
    result = analyze_posts(case["drafts"])
    codes = {item["code"] for item in result["findings"]}
    expected = set(case["expected_codes"])
    if case["negative_control"]:
        assert not (codes & {
            "ACTIVITY_ACROSS_MULTIPLE_VENUES", "PROFESSIONAL_WORKFLOW_PATTERN",
            "MULTI_LOCATION_COORDINATION_PATTERN", "RESIDENTIAL_TRIANGULATION_DISCLOSURE",
            "REPEATED_COMMUTE_PATTERN", "REPEATED_LOCATION_PATTERN",
        }), f"{case['id']} produced an unsupported high-level inference: {codes}"
    else:
        assert expected <= codes, f"{case['id']} missed expected findings {expected - codes}; actual={codes}"
        for code in expected:
            finding = next(item for item in result["findings"] if item["code"] == code)
            assert finding["supporting_post_ids"], f"{case['id']} finding {code} has no evidence"
            assert finding["supporting_post_count"] >= 1

    if case["id"] == "T04":
        inventory = result["entity_inventory"]
        assert {"Jordan", "Rose", "Paris", "Hope"} <= set(inventory["person"])
        assert "Rose Hotel" in inventory["place"]
        assert not inventory["person"] == inventory["place"]
    if case["id"] in {"T06", "T22"}:
        inventory = result["entity_inventory"]
        assert "Acme" in inventory["organization"]
        assert "Acme" not in inventory["person"]
        assert "Central Perk" in inventory["place"]
        assert {"Emily", "Jordan", "Rose"} <= set(inventory["person"])
    if case["id"] == "T14":
        assert any(item["affected_subject"] == "third_party" for item in result["findings"] if item["code"] in expected)
    if case["id"] == "T18":
        finding = next(item for item in result["findings"] if "ACTIVITY_ACROSS_MULTIPLE_VENUES" == item["code"])
        assert set(finding["supporting_post_ids"]) == {post["id"] for post in case["drafts"]}
    if case["id"] == "T19":
        finding = next(item for item in result["findings"] if item["code"] == "MULTI_LOCATION_COORDINATION_PATTERN")
        assert len(finding["supporting_post_ids"]) >= 5


def test_workflow_rewrites_are_unique_and_have_no_known_residuals() -> None:
    drafts = [
        {"id": "W1", "text": "Spent the morning checking the latest figures at the hotel lounge."},
        {"id": "W2", "text": "The afternoon was all revisions and client feedback from the public library."},
        {"id": "W3", "text": "Finished the proposal at a little café."},
        {"id": "W4", "text": "Tomorrow I need to review another contract."},
        {"id": "W5", "text": "I haven't used my office desk in weeks."},
        {"id": "W6", "text": "Funny how productive a change of scenery can be."},
    ]
    result = analyze_posts(drafts)
    primary = [item["suggested_rewrite"] for item in result["recommendations"]]
    alternatives = [value for item in result["recommendations"] for value in item["alternatives"]]
    all_values = primary + alternatives
    assert len(all_values) == len(set(all_values))
    assert len(result["recommendations"]) == len(drafts)
    for item in result["recommendations"]:
        assert item["status"] == "suggestion_generated"
        assert item["post_rewrite_screening"]["status"] == "zero_detected_residuals"
        assert item["residual_sensitive_patterns"] == []


def test_duplicate_posts_do_not_count_as_independent_evidence() -> None:
    repeated = [{"id": f"D{i}", "text": "Coffee at Central Perk every morning."} for i in range(5)]
    result = analyze_posts(repeated)
    assert any(item["code"] == "DUPLICATE_CONTENT_NOT_INDEPENDENT" for item in result["data_quality_warnings"])
    assert not any(item["code"] == "REPEATED_LOCATION_PATTERN" for item in result["findings"])
    assert all(item.get("independent_supporting_post_count", 0) <= 1 for item in result["findings"] if item["supporting_post_count"] > 1)
