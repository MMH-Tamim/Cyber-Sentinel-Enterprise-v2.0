from cyber_sentinel.analyzer import analyze_posts
from cyber_sentinel.context import classify_post
from cyber_sentinel.extractors import canonical, extract_features
from cyber_sentinel.normalization import normalize_posts
from cyber_sentinel.recommendations import _sanitize


def _codes(result):
    return {finding["code"] for finding in result["findings"]}


def test_alder_row_location_without_preposition_is_detected():
    result = analyze_posts([
        {"id": "A", "text": "Alder Row 7am bus."},
        {"id": "B", "text": "Alder Row bus again."},
        {"id": "C", "text": "Alder Row stop coffee."},
    ])
    assert "REPEATED_LOCATION_PATTERN" in _codes(result)
    finding = next(item for item in result["findings"] if item["code"] == "REPEATED_LOCATION_PATTERN")
    assert finding["supporting_post_count"] == 3
    assert set(finding["supporting_post_ids"]) == {"A", "B", "C"}


def test_ironwood_gym_and_larkspur_library_are_extracted():
    posts = [
        {"id": "G1", "text": "Ironwood Gym 6am."}, {"id": "G2", "text": "Ironwood again."}, {"id": "G3", "text": "Locker 12 at Ironwood Gym."},
        {"id": "L1", "text": "Larkspur Library storytime."}, {"id": "L2", "text": "Larkspur Library again."},
    ]
    result = analyze_posts(posts)
    repeated = [f for f in result["findings"] if f["code"] == "REPEATED_LOCATION_PATTERN"]
    labels = {f["possible_inference"] for f in repeated}
    assert any("Ironwood Gym" in value for value in labels)
    assert any("Larkspur Library" in value for value in labels)


def test_location_abbreviations_normalize_without_fuzzy_merging():
    assert canonical("Maple St.") == canonical("Maple Street")
    assert canonical("Central Perk") != canonical("Central Park")
    result = analyze_posts([
        {"id": "1", "text": "Coffee at Central Perk."},
        {"id": "2", "text": "Lunch at Central Park."},
    ])
    repeated = [f for f in result["findings"] if f["code"] == "REPEATED_LOCATION_PATTERN"]
    assert not any(f["supporting_post_count"] == 2 for f in repeated)


def test_mixed_author_and_child_clause_is_not_discarded():
    context = classify_post({"id": "M", "text": "My daughter loves her school. I work at Acme HQ and leave at 5pm."})
    subjects = {segment["subject"] for segment in context["segments"]}
    assert "third_party" in subjects
    assert "author" in subjects
    result = analyze_posts([{"id": "M", "text": "My daughter loves her school. I work at Acme HQ and leave at 5pm."}])
    assert "WORKPLACE_CONTEXT_DISCLOSURE" in _codes(result)


def test_my_daughter_and_i_is_mixed_and_child_routine_is_flagged():
    result = analyze_posts([
        {"id": "1", "text": "I pick up my daughter from Larkspur Library every Monday at 5pm."},
        {"id": "2", "text": "I pick up my daughter from Larkspur Library every Wednesday at 5pm."},
    ])
    assert "CHILD_ROUTINE_DISCLOSURE" in _codes(result)


def test_historical_clause_does_not_hide_current_address():
    result = analyze_posts([{"id": "H", "text": "I used to live on Maple Street, but now I live at 14 Oak Street."}])
    finding = next(f for f in result["findings"] if f["code"] == "EXACT_ADDRESS_DISCLOSURE")
    assert "H" in finding["supporting_post_ids"]
    rec = next(r for r in result["recommendations"] if r["post_id"] == "H")
    assert "14 Oak Street" not in rec["suggested_rewrite"]


def test_hypothetical_marker_at_end_does_not_hide_first_person_activity():
    result = analyze_posts([
        {"id": "1", "text": "I visit Central Perk every day at 7am, for example."},
        {"id": "2", "text": "I visit Central Perk daily at 7am."},
    ])
    assert "REPEATED_LOCATION_PATTERN" in _codes(result)
    assert "EXPLICIT_ROUTINE_DISCLOSURE" in _codes(result)


def test_negated_fiction_phrase_does_not_suppress_real_activity():
    result = analyze_posts([
        {"id": "1", "text": "I am not writing a novel; I visit Central Perk every morning at 7am."},
        {"id": "2", "text": "I visit Central Perk at 7am."},
    ])
    assert "REPEATED_LOCATION_PATTERN" in _codes(result)


def test_hypothetical_only_content_is_not_treated_as_author_fact():
    result = analyze_posts([
        {"id": "1", "text": "Imagine someone who visits Central Perk every morning at 7am."},
        {"id": "2", "text": "Suppose a person works at Acme HQ."},
    ])
    assert result["total_findings_count"] == 0
    assert any("HYPOTHETICAL" in note["code"] for note in result["context_notes"])


def test_attributed_quote_is_separate_from_author_clause():
    context = classify_post({"id": "Q", "text": 'My friend said, "I live at 14 Oak Street." I work at Acme HQ.'})
    assert any(s["subject"] == "third_party" and s.get("quoted") for s in context["segments"])
    assert any(s["subject"] == "author" and "Acme" in s["text"] for s in context["segments"])


def test_unattributed_quote_is_not_assumed_to_be_author():
    context = classify_post({"id": "Q", "text": 'Someone posted "I live at 14 Oak Street."'})
    quote = next(s for s in context["segments"] if s.get("quoted"))
    assert quote["subject"] == "unknown"
    assert context["has_unattributed_quote"]


def test_thirteen_supporting_posts_all_receive_recommendations():
    posts = [{"id": f"P{i}", "text": f"Coffee at Central Perk day {i}."} for i in range(13)]
    result = analyze_posts(posts)
    finding = next(f for f in result["findings"] if f["code"] == "REPEATED_LOCATION_PATTERN")
    assert finding["supporting_post_count"] == 13
    assert len(finding["supporting_post_ids"]) == 13
    assert len(result["recommendations"]) == 13
    assert {r["post_id"] for r in result["recommendations"]} == {f"P{i}" for i in range(13)}


def test_all_weekdays_are_removed_from_suggestion():
    result = analyze_posts([{"id": "R", "text": "Gym Monday, Wednesday and Friday at 6pm."}])
    suggestion = result["recommendations"][0]["suggested_rewrite"]
    for day in ("Monday", "Wednesday", "Friday", "Mon", "Wed", "Fri"):
        assert day.casefold() not in suggestion.casefold()
    assert "6pm" not in suggestion


def test_email_phone_and_address_are_redacted():
    result = analyze_posts([{"id": "C", "text": "Contact me at person@example.com or 415-555-0198. Home: 14 Oak Street."}])
    suggestion = result["recommendations"][0]["suggested_rewrite"]
    assert "person@example.com" not in suggestion
    assert "415-555-0198" not in suggestion
    assert "14 Oak Street" not in suggestion


def test_activity_across_three_venues_is_cautiously_inferred():
    result = analyze_posts([
        {"id": "1", "text": "Working at Acme HQ today."},
        {"id": "2", "text": "Working from Central Perk."},
        {"id": "3", "text": "Working at Northstar Studio."},
    ])
    assert "ACTIVITY_ACROSS_MULTIPLE_VENUES" in _codes(result)
    finding = next(f for f in result["findings"] if f["code"] == "ACTIVITY_ACROSS_MULTIPLE_VENUES")
    assert finding["evidence_strength"] == "Tentative"


def test_graph_ids_are_unique_and_edges_reference_existing_nodes():
    result = analyze_posts([
        {"id": "1", "text": "Working at Acme HQ."},
        {"id": "2", "text": "Working at Acme HQ again."},
    ])
    graph = result["evidence_graph"]
    ids = [node["id"] for node in graph["nodes"]]
    assert len(ids) == len(set(ids))
    valid = set(ids)
    assert all(edge["source"] in valid and edge["target"] in valid for edge in graph["edges"])


def test_image_text_is_used_as_evidence_and_excerpt_source():
    result = analyze_posts([{"id": "I", "image_text": "My address is 14 Oak Street."}])
    finding = next(f for f in result["findings"] if f["code"] == "EXACT_ADDRESS_DISCLOSURE")
    assert finding["evidence"][0]["excerpt"]


def test_normalization_rejects_duplicate_ids_and_unknown_fields():
    try:
        normalize_posts([{"id": "X", "text": "one"}, {"id": "X", "text": "two"}])
    except ValueError as exc:
        assert "Duplicate" in str(exc)
    else:
        raise AssertionError("duplicate IDs should be rejected")
    try:
        normalize_posts([{"text": "one", "secret": "not allowed"}])
    except ValueError as exc:
        assert "unsupported fields" in str(exc)
    else:
        raise AssertionError("unknown fields should be rejected")


def test_empty_input_is_rejected():
    try:
        analyze_posts([])
    except ValueError as exc:
        assert "between 1 and" in str(exc)
    else:
        raise AssertionError("empty input should be rejected")


def test_findings_are_explicitly_paginated_and_all_posts_still_get_recommendations():
    posts = [{"id": f"A{i}", "text": f"My address is {1000+i} Oak Street."} for i in range(1001)]
    first = analyze_posts(posts)
    assert first["total_findings_count"] >= 1001
    assert first["findings_count"] == 1000
    assert first["findings_has_more"] is True
    assert first["findings_truncated"] is True
    assert first["recommendation_count"] == 1001
    second = analyze_posts(posts, findings_offset=1000)
    assert second["findings_count"] == first["total_findings_count"] - 1000
    assert second["findings_has_previous"] is True
    complete = analyze_posts(posts, findings_limit=None)
    assert complete["findings_count"] == complete["total_findings_count"]
    assert complete["findings_truncated"] is False


def test_rewrite_generalizes_ordinal_street_reference_with_venue():
    posts = [
        {"id": "1", "text": "Coffee at Central Perk on 5th."},
        {"id": "2", "text": "Lunch at Central Perk again."},
        {"id": "3", "text": "Working from Central Perk today."},
    ]
    result = analyze_posts(posts)
    recommendation = next(item for item in result["recommendations"] if item["post_id"] == "1")
    assert "Central Perk" not in recommendation["suggested_rewrite"]
    assert "on 5th" not in recommendation["suggested_rewrite"]


def test_unique_single_word_venue_alias_links_to_full_place_name():
    result = analyze_posts([
        {"id": "G1", "text": "Ironwood Gym 6am."},
        {"id": "G2", "text": "Ironwood again."},
        {"id": "G3", "text": "Locker 12."},
    ])
    finding = next(item for item in result["findings"] if item["code"] == "REPEATED_LOCATION_PATTERN")
    assert "Ironwood Gym" in finding["possible_inference"]
    assert set(finding["supporting_post_ids"]) == {"G1", "G2"}


def test_repeated_transit_clues_create_cautious_commute_pattern():
    result = analyze_posts([
        {"id": "A", "text": "Alder Row 7am bus."},
        {"id": "B", "text": "Alder Row bus again."},
        {"id": "C", "text": "Alder Row stop coffee."},
    ])
    finding = next(item for item in result["findings"] if item["code"] == "REPEATED_COMMUTE_PATTERN")
    assert set(finding["supporting_post_ids"]) == {"A", "B"}
    assert "do not establish" in finding["important_limit"]


def test_hq_can_be_an_explicit_workplace_cue():
    result = analyze_posts([
        {"id": "W1", "text": "First day at Acme HQ."},
        {"id": "W2", "text": "At Acme HQ until 5."},
        {"id": "W3", "text": "Leaving Acme, finally."},
    ])
    finding = next(item for item in result["findings"] if item["code"] == "WORKPLACE_CONTEXT_DISCLOSURE")
    assert set(finding["supporting_post_ids"]) >= {"W1", "W2"}


def test_alias_location_rewrite_removes_original_short_reference():
    result = analyze_posts([
        {"id": "G1", "text": "Ironwood Gym 6am."},
        {"id": "G2", "text": "Ironwood again."},
    ])
    recommendation = next(item for item in result["recommendations"] if item["post_id"] == "G2")
    assert "Ironwood" not in recommendation["suggested_rewrite"]
    assert recommendation["status"] == "suggestion_generated"


def test_historical_exact_address_is_still_reported_as_sensitive_identifier():
    result = analyze_posts([{"id": "OLD", "text": "I used to live at 14 Oak Street."}])
    assert "EXACT_ADDRESS_DISCLOSURE" in _codes(result)


def test_unique_alias_link_is_explained_in_sequence_reasoning():
    result = analyze_posts([
        {"id": "1", "text": "Ironwood Gym at 6am."},
        {"id": "2", "text": "Ironwood again."},
    ])
    links = result["sequence_reasoning"]["entity_alias_links"]
    assert any(link["post_id"] == "2" and link["observed"] == "Ironwood" and link["normalized"] == "Ironwood Gym" for link in links)


def test_ambiguous_place_prefix_is_not_merged():
    result = analyze_posts([
        {"id": "1", "text": "Coffee at Central Perk."},
        {"id": "2", "text": "Meeting at Central Station."},
        {"id": "3", "text": "Central again."},
    ])
    assert result["sequence_reasoning"]["entity_alias_links"] == []
    assert not any(f["code"] == "REPEATED_LOCATION_PATTERN" and f["supporting_post_count"] == 3 for f in result["findings"])


def test_street_abbreviation_does_not_separate_time_from_location():
    result = analyze_posts([
        {"id": "S1", "text": "Leaving Maple St. at 7am."},
        {"id": "S2", "text": "Back on Maple St. at 7am."},
    ])
    assert "REPEATED_PLACE_TIME_CLUSTER" in _codes(result)


def test_place_hint_only_posts_are_analyzed_and_have_evidence():
    result = analyze_posts([
        {"id": "P1", "place_hint": "Central Perk"},
        {"id": "P2", "place_hint": "Central Perk"},
    ])
    finding = next(item for item in result["findings"] if item["code"] == "REPEATED_LOCATION_PATTERN")
    assert set(finding["supporting_post_ids"]) == {"P1", "P2"}
    assert all(item["excerpt"] for item in finding["evidence"])


def test_strong_hypothetical_prefix_applies_even_with_first_person_pronoun():
    context = classify_post({"id": "H", "text": "Suppose I lived at 14 Oak Street and visited Central Perk every day."})
    assert context["segments"][0]["subject"] == "hypothetical"
    result = analyze_posts([{"id": "H", "text": "Suppose I lived at 14 Oak Street and visited Central Perk every day."}])
    assert "EXACT_ADDRESS_DISCLOSURE" not in _codes(result)


def test_hypothetical_marker_after_first_person_does_not_suppress_real_clause():
    context = classify_post({"id": "R", "text": "I visit Central Perk every day at 7am, for example."})
    assert context["segments"][0]["subject"] == "author"


def test_negated_historical_cue_does_not_mark_author_as_historical():
    context = classify_post({"id": "N", "text": "I never used to live at 14 Oak Street."})
    assert context["segments"][0]["subject"] == "author"



def test_social_meetings_are_not_misclassified_as_work_or_place_names():
    result = analyze_posts([
        {"id": "1", "text": "Meeting friends at Central Perk."},
        {"id": "2", "text": "Meeting friends at Northstar Studio."},
        {"id": "3", "text": "Meeting friends at Riverside Cafe."},
    ])
    activity_findings = [item for item in result["findings"] if item["code"] == "ACTIVITY_ACROSS_MULTIPLE_VENUES"]
    assert activity_findings
    assert all("social activities" in item["possible_inference"] for item in activity_findings)
    assert all("Meeting" not in item["possible_inference"] for item in result["findings"])


def test_weekday_tokens_are_not_extracted_as_place_entities():
    result = analyze_posts([
        {"id": "1", "text": "Gym Monday at 6pm."},
        {"id": "2", "text": "Gym Wednesday at 6pm."},
    ])
    place_nodes = [node for node in result["evidence_graph"]["nodes"] if node["id"].startswith("PLACE:")]
    assert not any(node.get("label", "").casefold() in {"monday", "wednesday"} for node in place_nodes)


def test_graph_edges_do_not_duplicate_identical_relations():
    result = analyze_posts([
        {"id": "1", "text": "Coffee at Central Perk. Lunch at Central Perk."},
        {"id": "2", "text": "Central Perk again."},
    ])
    edges = result["evidence_graph"]["edges"]
    normalized = [
        (edge.get("source"), edge.get("target"), edge.get("relation"), edge.get("subject"))
        for edge in edges
    ]
    assert len(normalized) == len(set(normalized))


def test_mixed_subject_is_explicit_in_child_routine_finding():
    result = analyze_posts([
        {"id": "1", "text": "I take my daughter to Larkspur Library every Monday at 5pm."},
        {"id": "2", "text": "I take my daughter to Larkspur Library every Wednesday at 5pm."},
    ])
    finding = next(item for item in result["findings"] if item["code"] == "CHILD_ROUTINE_DISCLOSURE")
    assert finding["affected_subject"] == "mixed"



def test_hypothetical_places_are_not_drawn_as_current_personal_graph_edges():
    result = analyze_posts([{"id": "H", "text": "Suppose I lived at 14 Oak Street and visited Central Perk every day."}])
    graph_places = [node for node in result["evidence_graph"]["nodes"] if node["type"] == "place"]
    assert graph_places == []



def test_historical_street_abbreviation_does_not_taint_current_home_anchor():
    text = "I used to live at 14 Oak St. I now live at 15 Pine Rd."
    context = classify_post({"id": "T", "text": text})
    assert [segment["subject"] for segment in context["segments"]] == ["author_historical", "author"]
    result = analyze_posts([{"id": "T", "text": text}])
    home_findings = [item for item in result["findings"] if item["code"] == "CURRENT_HOME_ANCHOR"]
    assert len(home_findings) == 1
    assert "15 Pine Rd" in home_findings[0]["possible_inference"]
    assert "Oak St" not in home_findings[0]["possible_inference"]
    historical_address = next(item for item in result["findings"] if item["code"] == "EXACT_ADDRESS_DISCLOSURE" and "14 Oak" in item["evidence"][0]["excerpt"])
    assert historical_address["affected_subject"] == "author"


def test_person_titles_are_not_extracted_as_places():
    result = analyze_posts([{"id": "T", "text": "Dr. Smith is my neighbor."}])
    place_nodes = [node for node in result["evidence_graph"]["nodes"] if node["type"] == "place"]
    assert place_nodes == []


def test_time_parser_accepts_24_hour_clock_and_rejects_invalid_am_pm_hour():
    from cyber_sentinel.extractors import extract_features

    valid_post = {"id": "T", "text": "Leaving Alder Row at 17:30."}
    valid_segment = classify_post(valid_post)["segments"][0]
    valid = extract_features(valid_post, valid_segment)
    assert "17:30" in valid["times"]

    invalid_post = {"id": "T", "text": "Leaving Alder Row at 19pm."}
    invalid_segment = classify_post(invalid_post)["segments"][0]
    invalid = extract_features(invalid_post, invalid_segment)
    assert "19pm" not in invalid["times"]



def test_hypothesis_graph_ids_remain_unique_across_finding_pages():
    posts = [{"id": f"A{i}", "text": f"My address is {1000+i} Oak Street."} for i in range(1001)]
    first = analyze_posts(posts, findings_offset=0, findings_limit=1000)
    second = analyze_posts(posts, findings_offset=1000, findings_limit=1000)
    first_ids = {node["id"] for node in first["evidence_graph"]["nodes"] if node["type"] == "hypothesis"}
    second_ids = {node["id"] for node in second["evidence_graph"]["nodes"] if node["type"] == "hypothesis"}
    assert first_ids.isdisjoint(second_ids)
    assert "HYPOTHESIS:1001" in second_ids


def test_recommendations_can_be_omitted_from_follow_on_finding_pages():
    result = analyze_posts([
        {"id": "1", "text": "Coffee at Central Perk."},
        {"id": "2", "text": "Lunch at Central Perk again."},
    ], include_recommendations=False)
    assert result["recommendation_count"] == 2
    assert result["recommendations"] == []
    assert result["recommendations_omitted"] is True


def test_person_names_after_relationship_or_meet_cues_are_not_places():
    from cyber_sentinel.context import classify_sequence
    from cyber_sentinel.extractors import extract_features

    samples = [
        {"id": "P1", "text": "My daughter Emily starts school at 8am."},
        {"id": "P2", "text": "I met Sarah Jones at Central Perk."},
        {"id": "P3", "text": "My wife Jennifer works at Acme HQ."},
    ]
    expected_venues = [set(), {"Central Perk"}, {"Acme HQ"}]
    for post, expected in zip(samples, expected_venues, strict=True):
        context = classify_sequence([post])[0]
        actual = {
            place["value"]
            for segment in context["segments"]
            for place in extract_features(post, segment)["places"]
        }
        assert actual == expected


def test_person_name_repetition_does_not_create_a_false_recurring_venue():
    result = analyze_posts([
        {"id": "P1", "text": "My daughter Emily starts school at 8am."},
        {"id": "P2", "text": "Emily has a school event on Friday."},
        {"id": "P3", "text": "Emily is excited about school again."},
    ])
    assert all(finding["code"] != "REPEATED_LOCATION_PATTERN" for finding in result["findings"])
    child_routine = next(finding for finding in result["findings"] if finding["code"] == "THIRD_PARTY_CHILD_ROUTINE_DISCLOSURE")
    assert child_routine["affected_subject"] == "third_party"
    assert child_routine["supporting_post_ids"] == ["P1", "P2"]


def test_central_perk_initialism_and_transliteration_aliases_are_redacted():
    result = analyze_posts([
        {"id": "A", "text": "C.P. b4 8 again."},
        {"id": "B", "text": "Central Pk was packed today."},
        {"id": "C", "text": "CPerk after another long day."},
    ])
    finding = next(item for item in result["findings"] if item["code"] == "REPEATED_LOCATION_PATTERN")
    assert set(finding["supporting_post_ids"]) == {"A", "B", "C"}
    suggestions = {item["post_id"]: item for item in result["recommendations"]}
    assert "C.P." not in suggestions["A"]["suggested_rewrite"]
    assert "Central Pk" not in suggestions["B"]["suggested_rewrite"]
    assert "CPerk" not in suggestions["C"]["suggested_rewrite"]


def test_descriptive_landmarks_do_not_create_commute_without_transit_evidence():
    result = analyze_posts([
        {"id": "1", "text": "Working near the big blue clock again."},
        {"id": "2", "text": "Same place where the old railway station used to be."},
        {"id": "3", "text": "My favourite corner beside the clock tower."},
        {"id": "4", "text": "Another afternoon at the renovated station square."},
    ])
    codes = _codes(result)
    assert "LANDMARK_CLUSTER_EXPOSURE" in codes
    assert "REPEATED_COMMUTE_PATTERN" not in codes


def test_before_work_does_not_turn_a_coffee_venue_into_an_employer():
    result = analyze_posts([
        {"id": "1", "text": "Morning coffee at Central Perk."},
        {"id": "2", "text": "Back to CP before work."},
        {"id": "3", "text": "Same little café near the old cinema again."},
    ])
    assert "RECURRING_DESCRIPTIVE_VENUE" in _codes(result)
    assert "WORKPLACE_CONTEXT_DISCLOSURE" not in _codes(result)


def test_child_caregiver_and_author_schedule_are_linked_as_mixed_coordination():
    result = analyze_posts([
        {"id": "C1", "text": "My daughter Emily starts her new school tomorrow."},
        {"id": "C2", "text": "Emily has swimming practice every Wednesday."},
        {"id": "C3", "text": "My husband collects her after practice."},
        {"id": "C4", "text": "I usually finish work around 5:30 and meet them near the sports centre."},
    ])
    finding = next(f for f in result["findings"] if f["code"] == "FAMILY_TEMPORAL_COORDINATION")
    assert finding["affected_subject"] == "mixed"
    assert set(finding["supporting_post_ids"]) == {"C1", "C2", "C3", "C4"}


def test_unlinked_family_and_work_mentions_do_not_create_coordination_finding():
    result = analyze_posts([
        {"id": "N1", "text": "My daughter enjoys painting at home."},
        {"id": "N2", "text": "My husband likes swimming."},
        {"id": "N3", "text": "I usually finish work around 5:30."},
    ])
    assert not any(f["code"] == "FAMILY_TEMPORAL_COORDINATION" for f in result["findings"])
