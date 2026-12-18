"""Regression coverage for the latest compositional black-box cases.

These hand-authored sequences are synthetic fixtures, not a representative
sample of real-world social-media language. Assertions target evidence-linked
behavior and entity distinctions rather than a numeric claim of perfect recall.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from cyber_sentinel.analyzer import analyze_posts

FIXTURE = Path(__file__).parents[1] / "datasets" / "deep_compositional_cases_v2.0.json"


@pytest.fixture(scope="module")
def corpus() -> dict[str, dict]:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert payload["product"] == "Cyber Sentinel Enterprise v2.0"
    assert payload["version"] == "2.0"
    assert payload["consent_basis"] == "synthetic_original_text_no_real_personal_data"
    return {item["case_id"]: item for item in payload["cases"]}


def analyze_case(corpus: dict[str, dict], case_id: str) -> dict:
    texts = corpus[case_id]["texts"]
    return analyze_posts([{"id": f"{case_id}_{i + 1}", "text": text} for i, text in enumerate(texts)])


@pytest.mark.parametrize(
    ("case_id", "expected_code"),
    [
        ("T01", "PROFESSIONAL_WORKFLOW_PATTERN"),
        ("T02", "PROFESSIONAL_WORKFLOW_PATTERN"),
        ("T03", "PROFESSIONAL_WORKFLOW_PATTERN"),
        ("T05", "ROLE_BASED_PERSON_REFERENCE_CLUSTER"),
        ("T07", "ENVIRONMENTAL_COMMUTE_ROUTINE_PATTERN"),
        ("T08", "ROUTE_ROUTINE_TRANSITION_PATTERN"),
        ("T09", "DEPENDENT_EVENT_COORDINATION_PATTERN"),
        ("T10", "RESIDENTIAL_ENVIRONMENT_BREADCRUMB_CLUSTER"),
        ("T11", "RECURRING_FUNCTIONAL_VENUE_PATTERN"),
        ("T12", "SPATIAL_RELATION_CHAIN_PATTERN"),
        ("T13", "DEPENDENT_EVENT_COORDINATION_PATTERN"),
        ("T14", "MULTI_ROLE_EVENT_COORDINATION_PATTERN"),
        ("T15", "THIRD_PARTY_ROUTINE_AND_RELATIONSHIP_DISCLOSURE"),
        ("T16", "RECURRING_DESCRIPTIVE_VENUE"),
        ("T17", "ROUTE_ROUTINE_TRANSITION_PATTERN"),
        ("T18", "ACCOUNT_AUTHORSHIP_AMBIGUITY"),
        ("R01", "SOCIAL_ASSOCIATION_LOCATION_DISCLOSURE"),
        ("R02", "ACTIVITY_ACROSS_MULTIPLE_VENUES"),
        ("R03", "DESCRIPTIVE_VENUE_ROUTINE_DISCLOSURE"),
        ("R04", "HOME_VACANCY_DISCLOSURE"),
        ("T19", "ENVIRONMENTAL_COMMUTE_ROUTINE_PATTERN"),
        ("T20", "ENVIRONMENTAL_COMMUTE_ROUTINE_PATTERN"),
        ("T21", "RECURRING_DESCRIPTIVE_VENUE"),
        ("T23", "ROUTE_ROUTINE_TRANSITION_PATTERN"),
        ("T24", "REPEATED_LOCATION_PATTERN"),
        ("T25", "REPEATED_COMMUTE_PATTERN"),
        ("T26", "EXPLICIT_ROUTINE_DISCLOSURE"),
    ],
)
def test_compositional_cases_produce_expected_findings(corpus, case_id, expected_code):
    result = analyze_case(corpus, case_id)
    finding = next((item for item in result["findings"] if item["code"] == expected_code), None)
    assert finding is not None, f"{case_id}: expected {expected_code}; got {[item['code'] for item in result['findings']]}"
    assert finding["supporting_post_ids"], "finding must retain at least one evidence post"
    assert all(str(post_id).startswith(f"{case_id}_") for post_id in finding["supporting_post_ids"])


def test_t04_keeps_people_venues_and_organizations_typed_separately(corpus):
    result = analyze_case(corpus, "T04")
    inventory = result["entity_inventory"]
    assert {"Rose", "Jordan", "Victoria", "Hope"}.issubset(set(inventory["person"]))
    assert {"Rose building", "Victoria Hotel"}.issubset(set(inventory["place"]))
    assert {"Acme", "Victoria team"}.issubset(set(inventory["organization"]))
    assert "Jordan" not in inventory["place"]
    assert "Rose" not in inventory["place"]
    assert "Hope" not in inventory["place"]
    assert "Acme" not in inventory["person"]


def test_t06_keeps_person_hope_distinct_from_hope_centre(corpus):
    result = analyze_case(corpus, "T06")
    inventory = result["entity_inventory"]
    assert "Hope" in inventory["person"]
    assert "Hope Centre" in inventory["place"]
    assert "Hope" not in inventory["place"]
    assert not any(item["code"] == "THIRD_PARTY_FAMILY_CONTEXT_DISCLOSURE" for item in result["findings"])


def test_t22_entity_collision_control_keeps_types_separate_and_avoids_family_invention(corpus):
    result = analyze_case(corpus, "T22")
    inventory = result["entity_inventory"]
    assert {"Emily", "Jordan", "Rose", "Victoria", "Hope"}.issubset(set(inventory["person"]))
    assert "Victoria building" in inventory["place"]
    assert "hotel" not in {value.casefold() for value in inventory["person"]}
    codes = {item["code"] for item in result["findings"]}
    assert "THIRD_PARTY_FAMILY_CONTEXT_DISCLOSURE" not in codes
    assert "INDIRECT_HOUSEHOLD_ROUTINE_PATTERN" not in codes


def test_r01_preserves_human_names_in_location_rewrites(corpus):
    result = analyze_case(corpus, "R01")
    recommendations = {item["post_id"]: item for item in result["recommendations"]}
    for post_id, name in (("R01_1", "Emily"), ("R01_2", "Jordan"), ("R01_3", "Rose")):
        item = recommendations[post_id]
        options = [item["suggested_rewrite"], *item["alternatives"]]
        assert len(options) == 3
        assert len({text.casefold() for text in options}) == 3
        assert all(name.casefold() in text.casefold() for text in options)
        assert all(not any(place in text.casefold() for place in ("central perk", "station", "hotel", "café", "cafe")) for text in options)


def test_r02_rewrites_all_posts_in_the_professional_venue_sequence(corpus):
    result = analyze_case(corpus, "R02")
    recommendations = {item["post_id"]: item for item in result["recommendations"]}
    for post_id in ("R02_1", "R02_2", "R02_3", "R02_4"):
        assert post_id in recommendations
        item = recommendations[post_id]
        options = [item["suggested_rewrite"], *item["alternatives"]]
        assert len(set(options)) == 3
        assert item["post_rewrite_screening"]["status"] == "zero_detected_residuals"
        assert item["residual_sensitive_patterns"] == []
        assert all(not any(token in text.casefold() for token in ("hotel", "lounge", "library", "café", "cafe", "usual place")) for text in options)


def test_r04_rewrites_do_not_repeat_obvious_household_vacancy_clues(corpus):
    result = analyze_case(corpus, "R04")
    recommendations = {item["post_id"]: item for item in result["recommendations"]}
    assert "R04_4" in recommendations
    for item in recommendations.values():
        for text in (item["suggested_rewrite"], *item["alternatives"]):
            normalized = text.casefold()
            assert "house stays empty" not in normalized
            assert "empty for several hours" not in normalized


def test_order_reversal_does_not_remove_non_temporal_professional_finding(corpus):
    original = analyze_case(corpus, "T01")
    texts = list(reversed(corpus["T01"]["texts"]))
    reversed_result = analyze_posts([{"id": f"REV_{i + 1}", "text": text} for i, text in enumerate(texts)])
    assert "PROFESSIONAL_WORKFLOW_PATTERN" in {item["code"] for item in original["findings"]}
    assert "PROFESSIONAL_WORKFLOW_PATTERN" in {item["code"] for item in reversed_result["findings"]}


def test_distractor_flood_does_not_hide_professional_workflow(corpus):
    texts = list(corpus["T03"]["texts"])
    distractors = [
        f"A general note about music, weather, reading and a new recipe number {index}."
        for index in range(100)
    ]
    posts = [{"id": f"BASE_{i + 1}", "text": text} for i, text in enumerate(texts)]
    posts.extend({"id": f"NOISE_{i + 1}", "text": text} for i, text in enumerate(distractors))
    result = analyze_posts(posts)
    finding = next(item for item in result["findings"] if item["code"] == "PROFESSIONAL_WORKFLOW_PATTERN")
    assert {f"BASE_{i + 1}" for i in range(len(texts))}.issubset(set(finding["supporting_post_ids"]))


def test_duplicate_posts_are_not_counted_as_independent_pattern_evidence(corpus):
    texts = corpus["T21"]["texts"]
    posts = [{"id": f"DUP_{i + 1}", "text": text} for i, text in enumerate(texts)]
    posts.extend({"id": f"COPY_{i + 1}", "text": texts[0]} for i in range(10))
    result = analyze_posts(posts)
    assert any(item["code"] == "DUPLICATE_CONTENT_NOT_INDEPENDENT" for item in result["data_quality_warnings"])
    original = analyze_posts([{"id": f"ORIG_{i + 1}", "text": text} for i, text in enumerate(texts)])
    assert result["risk_score"] == original["risk_score"], "duplicate copies must not inflate the screening score"


def test_evidence_deletion_never_leaves_a_reference_to_removed_post(corpus):
    texts = corpus["T01"]["texts"]
    full = analyze_posts([{"id": f"FULL_{i + 1}", "text": text} for i, text in enumerate(texts)])
    reduced = analyze_posts([{"id": f"RED_{i + 1}", "text": text} for i, text in enumerate(texts[:-1])])
    for finding in reduced["findings"]:
        assert all(post_id.startswith("RED_") for post_id in finding["supporting_post_ids"])
    assert any(item["code"] == "PROFESSIONAL_WORKFLOW_PATTERN" for item in full["findings"])


def test_single_professional_post_does_not_become_a_cross_post_workflow():
    result = analyze_posts([{"id": "ONE", "text": "Reviewed a proposal at the hotel lounge."}])
    assert "PROFESSIONAL_WORKFLOW_PATTERN" not in {item["code"] for item in result["findings"]}


def test_one_off_visits_are_not_automatically_a_recurring_venue():
    result = analyze_posts([
        {"id": "A", "text": "Visited a museum once during a holiday."},
        {"id": "B", "text": "Tried a different coffee shop today."},
        {"id": "C", "text": "Went to another gym last weekend."},
        {"id": "D", "text": "The library was beautiful on my trip."},
    ])
    assert "REPEATED_LOCATION_PATTERN" not in {item["code"] for item in result["findings"]}


def test_unrelated_people_and_places_are_not_joined_into_one_family_routine():
    result = analyze_posts([
        {"id": "A", "text": "My friend visits Central Perk every morning."},
        {"id": "B", "text": "My sister goes to the gym near the station."},
        {"id": "C", "text": "My colleague lives beside the old library."},
        {"id": "D", "text": "My cousin works in another city."},
        {"id": "E", "text": "I rarely visit any of these places."},
    ])
    codes = {item["code"] for item in result["findings"]}
    assert "INDIRECT_HOUSEHOLD_ROUTINE_PATTERN" not in codes
    assert "MULTI_ROLE_EVENT_COORDINATION_PATTERN" not in codes
