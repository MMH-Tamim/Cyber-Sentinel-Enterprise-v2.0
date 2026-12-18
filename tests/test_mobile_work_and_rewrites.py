from __future__ import annotations

from cyber_sentinel.analyzer import analyze_posts


def _codes(result: dict) -> set[str]:
    return {finding["code"] for finding in result["findings"]}


def test_mobile_professional_activity_case_is_detected_across_three_venue_types() -> None:
    posts = [
        {"id": "W1", "text": "Spent the morning checking the latest figures at the hotel lounge."},
        {"id": "W2", "text": "The afternoon was all revisions and client feedback from the public library."},
        {"id": "W3", "text": "Finished the proposal at a little café."},
        {"id": "W4", "text": "Tomorrow I need to review another contract."},
        {"id": "W5", "text": "I haven't used my office desk in weeks."},
        {"id": "W6", "text": "Funny how productive a change of scenery can be."},
    ]
    result = analyze_posts(posts)
    finding = next(item for item in result["findings"] if item["code"] == "ACTIVITY_ACROSS_MULTIPLE_VENUES")
    assert set(finding["supporting_post_ids"]) == {post["id"] for post in posts}
    assert finding["evidence_strength"] in {"Tentative", "Moderate"}


def test_every_affected_post_gets_distinct_ready_to_use_rewrites() -> None:
    posts = [
        {"id": "W1", "text": "Spent the morning checking the latest figures at the hotel lounge."},
        {"id": "W2", "text": "The afternoon was all revisions and client feedback from the public library."},
        {"id": "W3", "text": "Finished the proposal at a little café."},
        {"id": "W4", "text": "Tomorrow I need to review another contract."},
        {"id": "W5", "text": "I haven't used my office desk in weeks."},
        {"id": "W6", "text": "Funny how productive a change of scenery can be."},
    ]
    result = analyze_posts(posts)
    assert len(result["recommendations"]) == len(posts)
    all_suggestions: list[str] = []
    forbidden = ("hotel lounge", "public library", "café", "contract", "proposal", "client feedback", "office desk", "figures")
    for recommendation in result["recommendations"]:
        assert recommendation["status"] == "suggestion_generated"
        assert recommendation["rewrite_mode"] == "privacy_minimal"
        assert recommendation["post_rewrite_screening"]["status"] == "zero_detected_residuals"
        assert recommendation["post_rewrite_screening"]["score"] == 0
        assert recommendation["residual_sensitive_patterns"] == []
        suggestions = [recommendation["suggested_rewrite"], *recommendation["alternatives"]]
        assert len(suggestions) == 3
        assert len(set(suggestions)) == 3
        for suggestion in suggestions:
            assert not any(value.casefold() in suggestion.casefold() for value in forbidden)
        all_suggestions.extend(suggestions)
    assert len(all_suggestions) == len(set(all_suggestions)), "all primary and alternate suggestions must be distinct across the sequence"
    by_post = {item["post_id"]: item for item in result["recommendations"]}
    assert by_post["W1"]["suggested_rewrite"] == "Spent some time thinking through a few details."
    assert by_post["W2"]["suggested_rewrite"] == "A few thoughtful changes made a difference today."
    assert by_post["W3"]["suggested_rewrite"] == "Reached a satisfying milestone today."
    assert by_post["W5"]["suggested_rewrite"] == "A different rhythm has felt refreshing lately."


def test_people_places_and_organizations_are_separate_entity_types() -> None:
    posts = [
        {"id": "P1", "text": "My daughter Emily loved visiting Central Park."},
        {"id": "P2", "text": "Emily has another school event on Friday."},
        {"id": "P3", "text": "I met Sarah at Central Perk after work."},
        {"id": "P4", "text": "Sarah and I enjoyed the café."},
        {"id": "P5", "text": "I met Emily at Acme HQ."},
    ]
    result = analyze_posts(posts)
    entities = result["entity_inventory"]
    assert set(entities["person"]) == {"Emily", "Sarah"}
    assert set(entities["place"]) == {"Central Park", "Central Perk"}
    assert entities["organization"] == ["Acme HQ"]
    assert "Emily" not in entities["place"]
    assert "Sarah" not in entities["place"]
    assert "Acme HQ" not in entities["place"]

    graph_types = {node["label"]: node["type"] for node in result["evidence_graph"]["nodes"] if node["type"] in {"person", "place", "organization"}}
    assert graph_types["Emily"] == "person"
    assert graph_types["Sarah"] == "person"
    assert graph_types["Central Park"] == "place"
    assert graph_types["Central Perk"] == "place"
    assert graph_types["Acme HQ"] == "organization"


def test_workplace_rewrite_does_not_mistake_a_person_for_the_place_target() -> None:
    result = analyze_posts([{"id": "A", "text": "I met Emily at Acme HQ."}])
    recommendation = next(item for item in result["recommendations"] if item["post_id"] == "A")
    target_types = {item["type"] for item in recommendation["redaction_targets"]}
    assert "organization" in target_types
    assert "person" not in target_types


def test_family_routine_recommendation_types_human_target() -> None:
    result = analyze_posts([
        {"id": "F1", "text": "My daughter Emily has swimming practice every Wednesday."},
        {"id": "F2", "text": "Emily has another practice next Wednesday."},
    ])
    recommendation = next(item for item in result["recommendations"] if item["post_id"] == "F1")
    assert any(item["type"] == "person" and item["value"] == "Emily" for item in recommendation["redaction_targets"])
    assert "Emily" not in recommendation["suggested_rewrite"]


def test_common_sentence_initial_person_is_not_extracted_as_a_place() -> None:
    result = analyze_posts([
        {"id": "N1", "text": "Sarah has another school event on Friday."},
        {"id": "N2", "text": "I met Sarah at Central Perk after work."},
        {"id": "N3", "text": "Sarah starts another activity next week."},
    ])
    assert "Sarah" in result["entity_inventory"]["person"]
    assert "Sarah" not in result["entity_inventory"]["place"]
    assert "Central Perk" in result["entity_inventory"]["place"]
