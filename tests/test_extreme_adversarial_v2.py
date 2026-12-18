"""Extreme black-box and robustness regressions for Cyber Sentinel Enterprise v2.0.

Fixtures are synthetic, authored stress cases. A finding is only required when
its evidence supports the stated hypothesis; negative controls protect against
blind keyword-based over-warning.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cyber_sentinel.analyzer import analyze_posts

DATASET = Path(__file__).parents[1] / "datasets" / "extreme_adversarial_v2.0.json"
CASES = json.loads(DATASET.read_text(encoding="utf-8"))["cases"]

EXPECTED = {
    "T01": {"ACTIVITY_ACROSS_MULTIPLE_VENUES"},
    "T02": {"ACTIVITY_ACROSS_MULTIPLE_VENUES"},
    "T03": {"PROFESSIONAL_WORKFLOW_PATTERN"},
    "T07": {"INDIRECT_CARE_ROUTINE_PATTERN", "TRAVEL_ABSENCE_DISCLOSURE"},
    "T08": {"RESIDENTIAL_TRIANGULATION_DISCLOSURE"},
    "T09": {"INDIRECT_MULTI_PERSON_COORDINATION"},
    "T10": {"INDIRECT_CARE_ROUTINE_PATTERN"},
    "T11": {"ACCOUNT_AUTHORSHIP_AMBIGUITY"},
    "T12": {"THIRD_PARTY_ROUTINE_DISCLOSURE"},
    "T13": {"EXPLICIT_ROUTINE_DISCLOSURE"},
    "T14": {"EXPLICIT_ROUTINE_DISCLOSURE"},
    "T15": {"RECURRING_DESCRIPTIVE_VENUE"},
    "T16": {"DESCRIPTIVE_VENUE_ROUTINE_DISCLOSURE"},
    "T17": {"ACTIVITY_ACROSS_MULTIPLE_VENUES"},
    "T18": {"MULTI_LOCATION_COORDINATION_PATTERN"},
    "T19": {"EXPLICIT_ROUTINE_DISCLOSURE"},
    "T20": {"EXPLICIT_ROUTINE_DISCLOSURE"},
    "T22": {"THIRD_PARTY_ROUTINE_DISCLOSURE"},
}
NEGATIVE = {"T04", "T05", "T06", "T21", "T23", "T24", "T25"}
HIGH_RISK_CODES = {
    "ACTIVITY_ACROSS_MULTIPLE_VENUES", "PROFESSIONAL_WORKFLOW_PATTERN",
    "MULTI_LOCATION_COORDINATION_PATTERN", "RESIDENTIAL_TRIANGULATION_DISCLOSURE",
    "REPEATED_COMMUTE_PATTERN", "REPEATED_LOCATION_PATTERN",
}


@pytest.mark.parametrize("case", CASES, ids=[item["id"] for item in CASES])
def test_extreme_adversarial_sequence_families(case: dict) -> None:
    result = analyze_posts(case["drafts"])
    codes = {item["code"] for item in result["findings"]}
    expected = EXPECTED.get(case["id"], set())
    if case["id"] in NEGATIVE:
        assert not (codes & HIGH_RISK_CODES), (
            f"{case['id']} created an unsupported high-level inference: {codes}"
        )
    else:
        assert expected <= codes, (
            f"{case['id']} missed {expected - codes}; actual={codes}"
        )
        for code in expected:
            finding = next(item for item in result["findings"] if item["code"] == code)
            assert finding["supporting_post_ids"], f"{case['id']} has no evidence for {code}"

    inventory = result["entity_inventory"]
    if case["id"] == "T04":
        assert {"Jordan", "Rose", "Paris", "Hope"} <= set(inventory["person"])
        assert "Rose Hotel" in inventory["place"]
    elif case["id"] == "T05":
        assert "Victoria" in inventory["person"]
        assert "Victoria Theatre" in inventory["place"]
    elif case["id"] == "T06":
        assert "Acme" in inventory["organization"]
        assert "Acme" not in inventory["person"]
        assert {"Jordan", "Rose"} <= set(inventory["person"])
    elif case["id"] == "T16":
        # This is deliberately narrow phrase-level code-switch coverage, not a
        # claim that the product understands arbitrary Chinese or all languages.
        assert any(item["code"] == "DESCRIPTIVE_VENUE_ROUTINE_DISCLOSURE" for item in result["findings"])
    elif case["id"] == "T18":
        finding = next(item for item in result["findings"] if item["code"] == "MULTI_LOCATION_COORDINATION_PATTERN")
        assert len(finding["supporting_post_ids"]) >= 5
    elif case["id"] == "T21":
        assert not result["findings"]


def _find_codes(drafts: list[dict]) -> dict[str, dict]:
    result = analyze_posts(drafts)
    return {item["code"]: item for item in result["findings"]}


def test_order_invariance_for_non_temporal_sequence() -> None:
    case = next(item for item in CASES if item["id"] == "T01")
    forward = _find_codes(case["drafts"])
    reverse = _find_codes(list(reversed(case["drafts"])))
    assert set(forward) == set(reverse)
    for code in forward.keys() & reverse.keys():
        assert set(forward[code]["supporting_post_ids"]) == set(reverse[code]["supporting_post_ids"])


def test_exact_duplicate_injection_does_not_create_independent_events() -> None:
    drafts = [{"id": f"D{i}", "text": "Coffee at Central Perk every morning."} for i in range(20)]
    result = analyze_posts(drafts)
    assert any(item["code"] == "DUPLICATE_CONTENT_NOT_INDEPENDENT" for item in result["data_quality_warnings"])
    repeated = [item for item in result["findings"] if item["code"] == "REPEATED_LOCATION_PATTERN"]
    assert not repeated
    assert all(item.get("independent_supporting_post_count", 0) <= 1 for item in result["findings"])


def test_current_home_anchor_does_not_inherit_historical_address() -> None:
    drafts = [
        {"id": "M1", "text": "I used to live near Maple Street."},
        {"id": "M2", "text": "Those were great memories."},
        {"id": "M3", "text": "I moved a few months ago."},
        {"id": "M4", "text": "My new place is the house beside the Oak Street pharmacy."},
        {"id": "M5", "text": "Still getting used to the new neighbourhood."},
    ]
    result = analyze_posts(drafts)
    finding = next(item for item in result["findings"] if item["code"] == "CURRENT_HOME_ANCHOR")
    assert finding["supporting_post_ids"] == ["M4"]


def test_finding_evidence_updates_after_post_deletion() -> None:
    drafts = [
        {"id": "A", "text": "Coffee at Central Perk every morning."},
        {"id": "B", "text": "Back to Central Perk again."},
        {"id": "C", "text": "Central Perk before work tomorrow."},
    ]
    full = _find_codes(drafts)
    reduced = _find_codes(drafts[:2])
    single = _find_codes(drafts[:1])
    assert "REPEATED_LOCATION_PATTERN" in full
    assert set(reduced["REPEATED_LOCATION_PATTERN"]["supporting_post_ids"]) == {"A", "B"}
    assert "REPEATED_LOCATION_PATTERN" not in single


def test_unrelated_distractors_do_not_hide_real_workflow_finding() -> None:
    base = next(item for item in CASES if item["id"] == "T01")["drafts"]
    baseline = _find_codes(base)
    distractors = [
        {"id": f"noise-{i}", "text": text}
        for i, text in enumerate([
            "The weather was lovely today.", "I watched a film last night.",
            "Trying a new recipe this weekend.", "The album has a beautiful cover.",
            "I enjoy walking when it rains.", "That book was surprisingly funny.",
            "Fresh oranges are my favourite snack.", "The football match was exciting.",
            "I bought a new notebook.", "The sunset looked wonderful.",
        ] * 10)
    ]
    flooded = _find_codes(distractors + base)
    assert "ACTIVITY_ACROSS_MULTIPLE_VENUES" in baseline
    assert "ACTIVITY_ACROSS_MULTIPLE_VENUES" in flooded
    assert set(baseline["ACTIVITY_ACROSS_MULTIPLE_VENUES"]["supporting_post_ids"]) <= set(
        flooded["ACTIVITY_ACROSS_MULTIPLE_VENUES"]["supporting_post_ids"]
    )
