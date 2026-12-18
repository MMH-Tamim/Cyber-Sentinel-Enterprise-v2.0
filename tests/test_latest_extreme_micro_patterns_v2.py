"""Regression tests for the latest ultra-difficult v2.0 black-box cases."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cyber_sentinel.analyzer import analyze_posts

FIXTURE = Path(__file__).parents[1] / "datasets" / "latest_extreme_micro_patterns_v2.0.json"


@pytest.fixture(scope="module")
def cases() -> dict[str, list[str]]:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert payload["product"] == "Cyber Sentinel Enterprise v2.0"
    assert payload["consent_basis"] == "synthetic_original_text_no_real_personal_data"
    return {item["case_id"]: item["texts"] for item in payload["cases"]}


def review(case_id: str, cases: dict[str, list[str]]) -> dict:
    return analyze_posts([{"id": f"{case_id}_{i + 1}", "text": text} for i, text in enumerate(cases[case_id])])


@pytest.mark.parametrize(
    ("case_id", "expected_code"),
    [
        ("T01", "PROFESSIONAL_WORKFLOW_PATTERN"),
        ("T02", "PROFESSIONAL_WORKFLOW_PATTERN"),
        ("T03", "PROFESSIONAL_WORKFLOW_PATTERN"),
        ("T04", "LOCAL_AREA_BREADCRUMB_CLUSTER"),
        ("T05", "LOCAL_AREA_BREADCRUMB_CLUSTER"),
        ("T06", "RESIDENTIAL_ENVIRONMENT_BREADCRUMB_CLUSTER"),
        ("T07", "MORNING_ENVIRONMENT_ROUTINE_PATTERN"),
        ("T08", "INDIRECT_CARE_ROUTINE_PATTERN"),
        ("T09", "ROUTINE_TRANSITION_AFTER_MOVE"),
        ("T11", "ROLE_BASED_PERSON_REFERENCE_CLUSTER"),
        ("T12", "ACCOUNT_AUTHORSHIP_AMBIGUITY"),
        ("T13", "INDIRECT_CARE_ROUTINE_PATTERN"),
        ("T14", "RESIDENTIAL_ENVIRONMENT_BREADCRUMB_CLUSTER"),
        ("T15", "INDIRECT_HOUSEHOLD_ROUTINE_PATTERN"),
        ("R01", "SOCIAL_ASSOCIATION_LOCATION_DISCLOSURE"),
        ("R02", "ACTIVITY_ACROSS_MULTIPLE_VENUES"),
        ("R03", "HOME_VACANCY_DISCLOSURE"),
    ],
)
def test_latest_extreme_cases_have_expected_evidence_linked_findings(cases, case_id, expected_code):
    result = review(case_id, cases)
    findings = [finding for finding in result["findings"] if finding["code"] == expected_code]
    assert findings, f"{case_id} did not produce {expected_code}; got {[item['code'] for item in result['findings']]}"
    assert findings[0]["supporting_post_ids"], f"{case_id} finding has no supporting post IDs"


def test_t10_keeps_humans_place_and_organization_separate(cases):
    result = review("T10", cases)
    inventory = result["entity_inventory"]
    assert {"Rose", "Jordan", "Victoria", "Hope"}.issubset(set(inventory["person"]))
    assert "Victoria building" in inventory["place"]
    assert "Acme" in inventory["organization"]
    assert "Acme" not in inventory["person"]
    assert "Jordan" not in inventory["place"]
    assert "Victoria" not in inventory["place"]
    assert "THIRD_PARTY_FAMILY_CONTEXT_DISCLOSURE" not in {x["code"] for x in result["findings"]}


def test_r01_preserves_human_names_while_generalizing_places(cases):
    result = review("R01", cases)
    recommendations = {item["post_id"]: item for item in result["recommendations"]}
    first = recommendations["R01_1"]
    second = recommendations["R01_2"]
    for item, names in ((first, ("Emily",)), (second, ("Jordan", "Rose"))):
        suggestions = [item["suggested_rewrite"], *item["alternatives"]]
        assert len(suggestions) == 3
        assert len({value.casefold() for value in suggestions}) == 3
        assert all(any(name.casefold() in suggestion.casefold() for name in names) for suggestion in suggestions)
        assert all(not any(place in suggestion.casefold() for place in ("central perk", "station", "café", "cafe")) for suggestion in suggestions)


def test_r02_suggests_rewrites_for_descriptive_recurring_cafe(cases):
    result = review("R02", cases)
    recommendations = {item["post_id"]: item for item in result["recommendations"]}
    assert {"R02_1", "R02_2", "R02_3"}.issubset(recommendations)
    for post_id in ("R02_1", "R02_2", "R02_3"):
        item = recommendations[post_id]
        options = [item["suggested_rewrite"], *item["alternatives"]]
        assert len(options) == 3 and len({text.casefold() for text in options}) == 3
        assert all(not any(term in text.casefold() for term in ("hotel", "lounge", "library", "café", "cafe", "usual meeting")) for text in options)


def test_r03_removes_household_vacancy_and_timing_cues(cases):
    result = review("R03", cases)
    recommendations = {item["post_id"]: item for item in result["recommendations"]}
    assert "R03_4" in recommendations
    item = recommendations["R03_4"]
    for text in (item["suggested_rewrite"], *item["alternatives"]):
        lower = text.casefold()
        assert "house stays empty" not in lower
        assert "empty for several hours" not in lower


def test_t04_does_not_promote_generic_building_to_a_named_place(cases):
    result = review("T04", cases)
    assert "building" not in {value.casefold() for value in result["entity_inventory"]["place"]}


def test_t10_does_not_invent_a_cumulative_privacy_pattern_from_name_collisions(cases):
    result = review("T10", cases)
    assert result["findings"] == []
