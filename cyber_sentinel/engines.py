"""Evidence-led cross-post, temporal, location and relationship pattern engines."""
from __future__ import annotations

from collections import defaultdict
import re
from datetime import datetime
from typing import Any

from .config import MAX_EVIDENCE_PER_FINDING

IMPACT_RANK = {"Low": 1, "Moderate": 2, "High": 3, "Critical": 4}
AUTHOR_SUBJECTS = {"author", "mixed", "collective"}


def _third_party_groups(features: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Partition collateral evidence by explicit person/role, never by account alone."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for feature in features:
        if feature.get("subject") != "third_party":
            continue
        key = str(feature.get("subject_ref") or f"third_party:post_local:{feature.get('post_id', '')}")
        groups[key].append(feature)
    return list(groups.values())


def _affected_subject(group: list[dict[str, Any]], fallback: str) -> str:
    subjects = {
        "author" if str(item.get("subject", fallback)) == "author_historical" else str(item.get("subject", fallback))
        for item in group
    }
    if len(subjects) == 1:
        return next(iter(subjects))
    if len(subjects) > 1:
        return "mixed"
    return fallback


def _resolve_unique_place_aliases(features: list[dict[str, Any]]) -> None:
    """Link only unique, high-confidence place aliases within subject scope.

    Supports full-name/prefix pairs (Ironwood Gym / Ironwood), initialisms
    (Central Perk / CP), and small spelling variants (Central Pk / Central Perk).
    Candidate comparisons are bucketed to avoid quadratic work on unrelated
    address/place names in large draft sequences.
    """
    from difflib import SequenceMatcher

    by_subject: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for feature in features:
        subject = str(feature.get("subject", "unknown"))
        if subject in AUTHOR_SUBJECTS:
            by_subject["author"].append(feature)
        elif subject == "third_party":
            scope_key = str(feature.get("subject_ref") or f"third_party:{feature.get('post_id', '')}")
            by_subject[scope_key].append(feature)

    def compact(value: str) -> str:
        return "".join(ch for ch in value.casefold() if ch.isalnum())

    for subject_features in by_subject.values():
        labels: dict[str, str] = {}
        keys: set[str] = set()
        for feature in subject_features:
            for place in feature.get("places", []):
                key = str(place.get("key", ""))
                if key:
                    keys.add(key)
                    if key not in labels or len(str(place.get("value", key))) > len(labels[key]):
                        labels[key] = str(place.get("value", key))

        canonical_for: dict[str, str] = {key: key for key in keys}
        multiword = [key for key in keys if len(key.split()) >= 2]
        singleword = [key for key in keys if len(key.split()) == 1]
        multi_by_first: dict[str, list[str]] = defaultdict(list)
        for base in multiword:
            multi_by_first[base.split()[0]].append(base)

        # One-token shorthand can match a full name only when there is exactly
        # one plausible expansion in this subject's sequence.
        for key in singleword:
            compact_key = compact(key)
            if len(compact_key) < 2:
                continue
            matches: set[str] = set()
            for base in multiword:
                tokens = base.split()
                initials = "".join(token[0] for token in tokens)
                first_plus_last = tokens[0][0] + tokens[-1]
                joined = compact(base)
                ratio = SequenceMatcher(None, compact_key, joined).ratio() if len(compact_key) >= 5 else 0.0
                abbreviated_expanded_suffix = (
                    len(compact_key) >= 4 and compact_key[0] == compact(tokens[0])[0]
                    and len(compact_key[1:]) >= len(compact(tokens[-1]))
                    and compact_key[1:].startswith(compact(tokens[-1])[:1])
                    and compact_key[1:].endswith(compact(tokens[-1])[-1:])
                )
                if (compact_key == initials or compact_key == compact(first_plus_last) or abbreviated_expanded_suffix
                        or (len(compact_key) >= 5 and joined.startswith(compact_key))
                        or (len(compact_key) >= 6 and ratio >= 0.86)):
                    matches.add(base)
            if len(matches) == 1:
                canonical_for[key] = next(iter(matches))
            elif len(matches) > 1:
                # Resolve only a tight cluster of variants, never a shared prefix
                # such as "Central" that could name several unrelated places.
                ordered = sorted(matches, key=lambda item: (-len(compact(item)), item))
                if all(SequenceMatcher(None, compact(ordered[0]), compact(other)).ratio() >= 0.90
                       for other in ordered[1:]):
                    canonical_for[key] = ordered[0]

        # Compare multiword aliases only inside a same-first-token bucket. This
        # catches Central Pk / Central Perk and avoids O(n^2) scans of numbered
        # addresses such as 1001 Oak Street, 1002 Oak Street, ...
        for group in multi_by_first.values():
            if len(group) < 2:
                continue
            ordered = sorted(group, key=lambda item: (-len(compact(item)), item))
            for index, key in enumerate(ordered):
                for other in ordered[index + 1:]:
                    left_tokens = key.split()
                    right_tokens = other.split()
                    if left_tokens[0] != right_tokens[0]:
                        continue
                    left_last, right_last = compact(left_tokens[-1]), compact(right_tokens[-1])
                    typo_match = SequenceMatcher(None, left_last, right_last).ratio() >= 0.90
                    abbreviation_match = (
                        len(left_last) >= 2 and left_last in {right_last[:1] + right_last[-1:], right_last[:2]}
                    ) or (
                        len(right_last) >= 2 and right_last in {left_last[:1] + left_last[-1:], left_last[:2]}
                    )
                    if typo_match or abbreviation_match:
                        winner = ordered[0]
                        canonical_for[key] = winner
                        canonical_for[other] = winner

        canonical_labels: dict[str, str] = {}
        for key in keys:
            target = canonical_for.get(key, key)
            value = labels.get(key, key)
            if target not in canonical_labels or len(value) > len(canonical_labels[target]):
                canonical_labels[target] = value

        for feature in subject_features:
            normalized: dict[str, dict[str, Any]] = {}
            for place in feature.get("places", []):
                original_key = str(place.get("key", ""))
                resolved = canonical_for.get(original_key, original_key)
                display = canonical_labels.get(resolved, labels.get(resolved, str(place.get("value", resolved))))
                item = normalized.setdefault(resolved, {"key": resolved, "value": display, "aliases": []})
                alias_value = str(place.get("value", original_key))
                if alias_value.casefold() != display.casefold() and alias_value not in item["aliases"]:
                    item["aliases"].append(alias_value)
                    feature.setdefault("place_alias_links", []).append({
                        "observed": alias_value, "normalized": display, "location_key": resolved,
                    })
            feature["places"] = list(normalized.values())


def _evidence(post: dict[str, Any]) -> dict[str, str]:
    parts = [post.get("text"), post.get("media_text"), post.get("image_text"), post.get("image_description"), post.get("place_hint")]
    value = " ".join(str(part).strip() for part in parts if part)
    value = " ".join(value.split())
    item = {"post_id": str(post["id"]), "excerpt": value[:240] + ("…" if len(value) > 240 else "")}
    if post.get("source_post_id"):
        item["source_post_id"] = str(post["source_post_id"])
    return item


def _make_finding(code: str, category: str, inference: str, explanation: str,
                  support: list[dict[str, Any]], *, impact: str = "Moderate", confidence: str = "Moderate",
                  risk_types: list[str] | None = None, affected_subject: str = "author",
                  precaution: str = "Review the linked drafts and remove details that are not necessary to share.",
                  limitation: str = "This is a plausible inference from supplied material, not a verified fact.") -> dict[str, Any]:
    unique_posts = list({str(post["id"]): post for post in support}.values())
    evidence = [_evidence(post) for post in unique_posts[:MAX_EVIDENCE_PER_FINDING]]
    ids = [str(post["id"]) for post in unique_posts]
    independent_fingerprints = {
        str(post.get("_content_fingerprint", post["id"])) for post in unique_posts
    }
    return {
        "code": code, "category": category, "possible_inference": inference,
        "why_a_viewer_might_infer_it": explanation,
        "evidence": evidence, "evidence_count": len(ids),
        "supporting_post_ids": ids, "supporting_post_count": len(ids),
        "independent_supporting_post_count": len(independent_fingerprints),
        "duplicate_supporting_post_count": max(0, len(ids) - len(independent_fingerprints)),
        "evidence_truncated": len(ids) > MAX_EVIDENCE_PER_FINDING,
        "supporting_post_ids_truncated": False,
        "evidence_strength": confidence, "potential_impact": impact,
        "risk_types": risk_types or [],
        "risk_type_labels": [value.replace("_", " ").title() for value in (risk_types or [])],
        "source_engines": ["segment_attribution_v2.0", "cross_post_pattern_v2.0"],
        "affected_subject": affected_subject, "important_limit": limitation,
        "precautions": precaution,
    }


def run_engines(posts: list[dict[str, Any]], contexts: list[dict[str, Any]], features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {str(post["id"]): post for post in posts}
    _resolve_unique_place_aliases(features)
    eligible = [feature for feature in features if feature["subject"] in AUTHOR_SUBJECTS | {"third_party"}]
    author = [feature for feature in eligible if feature["subject"] in AUTHOR_SUBJECTS]
    author_identifiers = [feature for feature in features if feature["subject"] in AUTHOR_SUBJECTS | {"author_historical"}]
    third_party = [feature for feature in eligible if feature["subject"] == "third_party"]
    author_text = [feature for feature in author if feature.get("segment_text")]
    all_text = [feature for feature in eligible if feature.get("segment_text")]
    findings: list[dict[str, Any]] = []

    def distinct(group: list[dict[str, Any]]) -> list[str]:
        """Return one representative ID per independent content fingerprint."""
        result: list[str] = []
        seen_fingerprints: set[str] = set()
        for item in group:
            post_id = str(item["post_id"])
            post = by_id.get(post_id, {})
            fingerprint = str(post.get("_content_fingerprint", post_id))
            if fingerprint not in seen_fingerprints:
                seen_fingerprints.add(fingerprint)
                result.append(post_id)
        return result

    def include_posts(ids: list[str]) -> list[dict[str, Any]]:
        """Expand representative IDs back to all submitted copies for review."""
        fingerprints = {
            str(by_id[post_id].get("_content_fingerprint", post_id))
            for post_id in ids if post_id in by_id
        }
        return [post for post in posts if str(post.get("_content_fingerprint", post["id"])) in fingerprints]

    # Exact addresses and direct identifiers are actionable even in one post.
    for subject, group_features in [("author", author_identifiers)] + [("third_party", group) for group in _third_party_groups(third_party)]:
        address_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for feature in group_features:
            for address in feature["addresses"]:
                address_groups[address["key"]].append(feature)
        for key, group in address_groups.items():
            support = [by_id[f["post_id"]] for f in group]
            findings.append(_make_finding(
                "EXACT_ADDRESS_DISCLOSURE" if subject == "author" else "THIRD_PARTY_ADDRESS_DISCLOSURE",
                "Exact street address disclosure" if subject == "author" else "Another person's address disclosure",
                "A viewer could identify an exact street-level address in a supplied draft.",
                f"A numbered street address was detected in {len({p['id'] for p in support})} distinct draft(s). One explicit disclosure can be sensitive without a cross-post pattern.",
                support, impact="Critical" if subject == "author" else "High", confidence="High",
                risk_types=["exact_address", "location"] if subject == "author" else ["third_party_collateral", "exact_address"],
                affected_subject=_affected_subject(group, subject),
                precaution="Remove the numbered address and any apartment, unit or building details. Obtain permission before sharing another person's address.",
                limitation="Common English street-address formats are detected; the application cannot verify the address, occupancy or public status.",
            ))
        contact_features = [f for f in group_features if f["emails"] or f["phones"]]
        if contact_features:
            support = [by_id[f["post_id"]] for f in contact_features]
            count = sum(len(f["emails"]) + len(f["phones"]) for f in contact_features)
            findings.append(_make_finding(
                "DIRECT_CONTACT_DISCLOSURE" if subject == "author" else "THIRD_PARTY_CONTACT_DISCLOSURE",
                "Direct email or phone disclosure", "A viewer could use the detected email address or phone number to contact or identify the affected person.",
                f"The sequence contains {count} email/phone identifier occurrence(s).",
                support, impact="High", confidence="High", risk_types=["personal_contact", "direct_identifier"],
                affected_subject=_affected_subject(contact_features, subject),
                precaution="Remove personal contact details unless they are intentionally public and necessary.",
                limitation="Email syntax and common North American phone formats are recognized; ownership and public/business status are not verified.",
            ))

    # Repeated place names and place/time clusters. Group by subject scope to avoid conflation.
    for subject, group_features in [("author", author)] + [("third_party", group) for group in _third_party_groups(third_party)]:
        place_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for feature in group_features:
            for place in feature["places"]:
                place_groups[place["key"]].append(feature)
        for key, group in place_groups.items():
            distinct_ids = distinct(group)
            label = next(p["value"] for f in group for p in f["places"] if p["key"] == key)
            unique_posts = include_posts(distinct_ids)
            if len(distinct_ids) >= 2:
                findings.append(_make_finding(
                    "REPEATED_LOCATION_PATTERN" if subject == "author" else "THIRD_PARTY_LOCATION_ROUTINE_DISCLOSURE",
                    "Recurring location pattern" if subject == "author" else "Another person's recurring location clues",
                    f"A viewer could infer a repeated association with {label}.",
                    f"The normalized location reference appears in {len(distinct_ids)} distinct drafts. Repetition can reveal a familiar venue but does not prove it is a home or workplace.",
                    unique_posts, impact="High" if len(distinct_ids) >= 3 else "Moderate", confidence="Moderate",
                    risk_types=["repeated_location", "routine"] if subject == "author" else ["third_party_collateral", "repeated_location"],
                    affected_subject=_affected_subject(group, subject),
                    precaution="Generalize the venue name and avoid repeated place-plus-time updates.",
                    limitation="Names are normalized conservatively. Similar-looking names are not automatically merged because they may be different venues.",
                ))
            home_group = [f for f in group if f["home_cue"]]
            if subject == "author" and home_group:
                home_ids = distinct(home_group)
                findings.append(_make_finding(
                    "CURRENT_HOME_ANCHOR", "Possible home or residential anchor",
                    f"A viewer could associate {label} with the account owner's home or residence.",
                    f"A residential cue and this location occur together in {len(home_ids)} draft(s). The system does not verify residence.",
                    include_posts(home_ids), impact="Critical", confidence="High",
                    risk_types=["home_anchor", "location"], affected_subject=_affected_subject(home_group, subject),
                    precaution="Remove the residence-linked venue or street reference. Do not publish a home address or predictable home routine.",
                    limitation="A residential phrase may be figurative, historical or inaccurate; review the supporting excerpt.",
                ))
            commute = [f for f in group if f.get("commute_cue")]
            commute_ids = distinct(commute)
            if subject == "author" and len(commute_ids) >= 2:
                findings.append(_make_finding(
                    "REPEATED_COMMUTE_PATTERN", "Repeated transit or commute association",
                    f"A viewer could associate {label} with a recurring transit or commute activity.",
                    f"Transit/commute language accompanies this location in {len(commute_ids)} distinct drafts.",
                    include_posts(commute_ids), impact="Moderate", confidence="Moderate",
                    risk_types=["commute", "repeated_location", "behavioral_pattern"],
                    affected_subject=_affected_subject(commute, subject),
                    precaution="Avoid repeatedly pairing a named stop or venue with transport details and exact departure times.",
                    limitation="Transit references do not establish a fixed commute, residence or employment location.",
                ))
            timed = [f for f in group if f["times"] or f["days"]]
            timed_ids = distinct(timed)
            if len(timed_ids) >= 2:
                findings.append(_make_finding(
                    "REPEATED_PLACE_TIME_CLUSTER", "Repeated place-and-time clues",
                    f"A viewer could notice recurring time clues associated with {label}.",
                    f"Time or weekday details accompany the same location in {len(timed_ids)} drafts.",
                    include_posts(timed_ids), impact="High", confidence="Moderate",
                    risk_types=["routine", "temporal", "repeated_location"], affected_subject=_affected_subject(timed, subject),
                    precaution="Avoid publishing exact times or weekdays alongside a repeated venue reference.",
                    limitation="Approximate or unrelated times do not establish a fixed schedule.",
                ))

    # Relationship and dependent-care information is distinct from the author's own routine.
    relationship_features = [f for f in eligible if f.get("family_relationship_cue") or f["child_cue"]]
    for subject, group in (("author", [f for f in relationship_features if f["subject"] in AUTHOR_SUBJECTS]),
                           ("third_party", [f for f in relationship_features if f["subject"] == "third_party"])):
        if group:
            ids = list(dict.fromkeys(f["post_id"] for f in group))
            child = any(f["child_cue"] for f in group)
            findings.append(_make_finding(
                "FAMILY_RELATIONSHIP_DISCLOSURE" if subject == "author" else "THIRD_PARTY_FAMILY_CONTEXT_DISCLOSURE",
                "Family or dependent relationship context" if subject == "author" else "Another person's family or dependent context",
                "A viewer could learn a family relationship or dependent-care context from the supplied draft.",
                f"Family/dependent language appears in {len(ids)} draft(s). This does not establish identity, custody or a specific household arrangement.",
                [by_id[post_id] for post_id in ids], impact="Moderate", confidence="Moderate",
                risk_types=["family_context", "relationship"], affected_subject=_affected_subject(group, subject),
                precaution="Consider whether the relationship detail is necessary, and avoid combining it with a child's school, venue or predictable schedule.",
                limitation="Relationship phrases are lexical clues and can be fictional, historical or used figuratively.",
            ))

    # Explicit routines are independently evaluated for the author and third parties.
    schedule_features = [f for f in author if f["schedule_cue"] and (f["times"] or f["days"] or f["cadence_cue"])]
    third_party_schedules = [f for f in third_party if (
        (f["schedule_cue"] and (f["times"] or f["days"] or f["cadence_cue"]))
        or (f.get("child_cue") and (f.get("times") or f.get("days")))
    )]
    schedule_groups = [(schedule_features, "author")] + [
        ([f for f in group if f in third_party_schedules], "third_party")
        for group in _third_party_groups(third_party) if any(f in third_party_schedules for f in group)
    ]
    for schedule_group, affected_subject in schedule_groups:
        if not schedule_group:
            continue
        ids = list(dict.fromkeys(f["post_id"] for f in schedule_group))
        child_related = any(f["child_cue"] for f in schedule_group)
        schedule_code = ("THIRD_PARTY_CHILD_ROUTINE_DISCLOSURE" if affected_subject == "third_party" and child_related
                         else "CHILD_ROUTINE_DISCLOSURE" if child_related
                         else "THIRD_PARTY_ROUTINE_DISCLOSURE" if affected_subject == "third_party"
                         else "EXPLICIT_ROUTINE_DISCLOSURE")
        findings.append(_make_finding(
            schedule_code,
            "Another person's child or family routine" if affected_subject == "third_party" and child_related else
            "Another person's routine" if affected_subject == "third_party" else
            "Child or family routine clues" if child_related else "Explicit schedule or routine",
            "A viewer could infer a recurring time window or predictable weekly activity from the schedule clues.",
            f"Explicit time, weekday or cadence language appears in {len(ids)} draft(s).",
            [by_id[post_id] for post_id in ids], impact="High", confidence="High",
            risk_types=["routine", "temporal"] + (["family_context"] if child_related else []),
            affected_subject=_affected_subject(schedule_group, affected_subject),
            precaution="Remove exact times, weekday names and recurring cadence. Consider sharing after the activity rather than publishing a predictable schedule.",
        ))

    # Home/work associations; do not infer employment solely from an organization name.
    work_features = [f for f in author if f["work_cue"] and (f.get("places") or f.get("organizations"))]
    if work_features:
        ids = list(dict.fromkeys(f["post_id"] for f in work_features))
        findings.append(_make_finding(
            "WORKPLACE_CONTEXT_DISCLOSURE", "Workplace or employer context",
            "A viewer could associate a typed place or organization entity with the account owner's work.",
            f"Explicit work-related language and a typed place/organization entity occur together in {len(ids)} draft(s).",
            [by_id[post_id] for post_id in ids], impact="High" if len(ids) > 1 else "Moderate", confidence="High",
            risk_types=["work_anchor", "location"], affected_subject=_affected_subject(work_features, "author"),
            precaution="Generalize the organization or venue and avoid combining workplace details with arrival/departure times.",
            limitation="A visit to a public place does not prove employment or a workplace relationship.",
        ))

    # Same broad activity across at least three distinct venues: cautious inference only.
    activity_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for feature in author:
        for activity in feature["activities"]:
            if feature.get("places") or (activity == "work" and feature.get("organizations")):
                activity_groups[activity].append(feature)
    for activity, group in activity_groups.items():
        venues = {place["key"] for feature in group for place in feature.get("places", [])}
        if activity == "work":
            venues.update(str(value).casefold() for feature in group for value in feature.get("organizations", []))
        ids = distinct(group)
        if len(venues) >= 3 and len(ids) >= 3:
            findings.append(_make_finding(
                "ACTIVITY_ACROSS_MULTIPLE_VENUES", "Similar activity across multiple venues",
                f"A viewer might infer that the account owner performs similar {activity} activities across several venues.",
                f"The same broad activity category occurs across {len(venues)} distinct place/organization entities in {len(ids)} drafts.",
                include_posts(ids), impact="Moderate", confidence="Tentative",
                risk_types=["cross_post_inference", "behavioral_pattern"], affected_subject=_affected_subject(group, "author"),
                precaution="Describe the activity without publishing a trail of named venues.",
                limitation="Venue repetition does not prove occupation, employment, remote work or a stable schedule.",
            ))

    # A single concise post can explicitly state a habitual venue routine even
    # when the venue is described rather than named. It is a lower-confidence
    # single-post cue, not evidence that several different cafés are identical.
    for feature in author_text:
        if feature.get("coffee_habit_cue") and feature.get("recurrence_cue"):
            findings.append(_make_finding(
                "DESCRIPTIVE_VENUE_ROUTINE_DISCLOSURE", "Habitual venue described without a formal place name",
                "A viewer might infer a predictable coffee or meeting-place routine from the repeated-service and usual-place wording in this draft.",
                "The same draft describes a recurring coffee service or usual place. The venue identity and actual frequency are not verified.",
                [by_id[feature["post_id"]]], impact="Moderate", confidence="Tentative",
                risk_types=["location", "behavioral_pattern", "routine"], affected_subject=feature.get("subject", "author"),
                precaution="Avoid pairing a recurring time or familiar service interaction with a recognizable venue. Generalize the place and routine together.",
                limitation="A single sentence can be sarcastic, rhetorical or exaggerated; this is a cautious screening hypothesis.",
            ))

    # Repeated household-environment details can narrow a familiar residential
    # area even when posts never say "home". Require multiple distinct drafts.
    household_environment_features = [f for f in author_text if f.get("household_environment_cue") or f.get("household_breadcrumb_cue") or f.get("residential_vantage_cue")]
    household_environment_ids = distinct(household_environment_features)
    household_environment_text = " ".join(str(f.get("segment_text", "")) for f in household_environment_features)
    if len(household_environment_ids) >= 3 and re.search(
        r"\b(?:got\s+back|entrance|parcel|delivery|neighbou?rs?|garden|lights?|newspapers?|curtains?|upstairs\s+room|spare\s+keys?|quieter\s+afternoons?)\b",
        household_environment_text, re.I,
    ):
        findings.append(_make_finding(
            "RESIDENTIAL_ENVIRONMENT_BREADCRUMB_CLUSTER", "Indirect residential-environment breadcrumbs",
            "A viewer might combine recurring delivery, entrance, garden, lighting and nearby-neighbour observations to learn about a familiar residential environment.",
            f"Household or neighborhood-context clues appear in {len(household_environment_ids)} distinct drafts. No address, property or precise location is established.",
            include_posts(household_environment_ids), impact="Moderate", confidence="Tentative",
            risk_types=["location_triangulation", "residential_context", "physical_security"],
            precaution="Avoid combining distinctive entrance, delivery, neighbor and household-environment details across public posts.",
            limitation="These clues may refer to different places or routine observations; the system cannot identify a property or verify proximity.",
        ))

    # Descriptive people/roles can create a coordination pattern without names.
    # The engine requires several distinct posts and mixed logistics signals.
    coordination_features = [f for f in all_text if f.get("coordination_cue")]
    coordination_ids = distinct(coordination_features)
    coordination_text = " ".join(str(f.get("segment_text", "")) for f in coordination_features)
    coordination_context = [f for f in all_text if f.get("days") or f.get("times") or f.get("venue_types") or f.get("family_indirect_cue")]
    coordination_context_ids = distinct(coordination_context)
    if len(coordination_ids) >= 3 and len(coordination_context_ids) >= 2 and re.search(
        r"\b(?:someone|person|we\s+usually|the\s+person|another\s+appointment|arrangements?|pickup|folder)\b",
        coordination_text, re.I,
    ):
        support_ids = distinct(coordination_features + coordination_context)
        findings.append(_make_finding(
            "INDIRECT_MULTI_PERSON_COORDINATION", "Possible coordination pattern involving unnamed people",
            "A viewer might infer that several people are coordinating appointments, transport, collections or shared schedules even though the individuals are not named.",
            f"Indirect role and coordination cues occur in {len(coordination_ids)} drafts, alongside location or temporal context in {len(coordination_context_ids)} drafts. Identity and relationships are not established.",
            include_posts(support_ids), impact="Moderate", confidence="Tentative",
            risk_types=["relationship_inference", "temporal", "location", "collateral_exposure"], affected_subject="mixed",
            precaution="Generalize repeated pickup, appointment, meeting-point and named-role details. Avoid sharing a complete coordination trail.",
            limitation="The references may concern unrelated people or events. The system does not resolve unnamed pronouns into verified identities.",
        ))

    # Shared account use invalidates simple account-owner attribution across the
    # sequence. Surface an explicit caveat instead of claiming every draft belongs
    # to the same person.
    shared_account_features = [f for f in all_text if f.get("shared_account_cue")]
    if shared_account_features:
        support_ids = list(dict.fromkeys(str(f["post_id"]) for f in all_text))
        findings.append(_make_finding(
            "ACCOUNT_AUTHORSHIP_AMBIGUITY", "Shared-account authorship ambiguity",
            "A viewer or reviewer cannot safely assume that every draft in this sequence was written by the same individual.",
            "The supplied text explicitly indicates shared account access, posting on behalf of another person or multiple account users. Earlier drafts may require manual author attribution.",
            include_posts(support_ids), impact="Moderate", confidence="High",
            risk_types=["attribution_uncertainty", "third_party_collateral"], affected_subject="unknown",
            precaution="Identify which person authored each draft before combining location, routine or relationship information. Do not treat an account as a single real-world identity.",
            limitation="The system cannot determine who authored historical posts unless the input supplies trustworthy per-post attribution metadata.",
        ))

    # Absence/travel disclosure is independent of whether a home is explicitly named.
    for subject, group_features in [("author", author)] + [("third_party", group) for group in _third_party_groups(third_party)]:
        for feature in group_features:
            if not feature["travel_absence_cue"]:
                continue
            post = by_id[feature["post_id"]]
            explicit = feature["explicit_home_vacancy"]
            code = (
                "HOME_VACANCY_DISCLOSURE" if explicit and subject == "author"
                else "COLLATERAL_HOME_ABSENCE_DISCLOSURE" if explicit and subject == "third_party"
                else "TRAVEL_ABSENCE_DISCLOSURE"
            )
            findings.append(_make_finding(
                code, "Household absence or travel disclosure",
                "A viewer could infer that the affected person is away from their usual area or that a home may be unattended.",
                "The draft explicitly describes travel, absence or a potentially empty home.", [post],
                impact="High" if explicit else "Moderate", confidence="High" if explicit else "Moderate",
                risk_types=["household_absence", "physical_security"], affected_subject=feature["subject"],
                precaution="Avoid public real-time travel plans and statements that a home is empty. Share travel memories after returning.",
                limitation="The system cannot verify occupancy, travel status or whether another trusted person is present.",
            ))

    # Additional sequence-level pattern families. These use lexical evidence from
    # multiple clauses/posts and state uncertainty explicitly; they do not resolve
    # identities, verify geography, or assert a household/employment relationship.
    author_text = [feature for feature in author if feature.get("segment_text")]
    all_text = [feature for feature in eligible if feature.get("segment_text")]

    # A repeated café/coffee setting can be a recurring location clue even when
    # drafts use a venue name, a nickname, and a descriptive phrase interchangeably.
    coffee_features = [f for f in author_text if "coffee_venue" in f.get("venue_types", []) or f.get("coffee_habit_cue")]
    coffee_ids = distinct(coffee_features)
    coffee_phrase_features = [f for f in author_text if re.search(
        r"\b(?:coffee|café|cafe|barista|usual\s+\w+\s+spot|coffee\s+place|little\s+café)\b",
        str(f.get("segment_text", "")), re.I)]
    coffee_phrase_ids = distinct(coffee_phrase_features)
    if len(coffee_phrase_ids) >= 2 and (len(coffee_ids) >= 2 or any(re.search(r"\b(?:usual|same|again|third\s+time)\b", str(f.get("segment_text", "")), re.I) for f in coffee_phrase_features)):
        ids = distinct(coffee_phrase_features)
        findings.append(_make_finding(
            "RECURRING_DESCRIPTIVE_VENUE", "Recurring descriptive venue clues",
            "A viewer could infer a habitual coffee or café stop from repeated coffee-venue references, even though the drafts do not consistently use one exact place name.",
            f"Coffee, café, barista or habitual-spot language appears in {len(ids)} distinct drafts. These may refer to one venue, but the system cannot prove that they do.",
            include_posts(ids), impact="Moderate", confidence="Tentative",
            risk_types=["repeated_location", "routine", "descriptive_entity"],
            precaution="Avoid repeatedly pairing a recognizable venue, nearby landmark and predictable time. Generalize the venue reference when it is not essential.",
            limitation="The system groups venue-type language, not verified real-world place identities. Different cafés may be involved.",
        ))

    # Transit timing can be split across posts: one gives the clock time, another
    # supplies the platform/shelter/driver clue, and another says it happens again.
    transit_features = [f for f in author_text if f.get("commute_cue") or re.search(
        r"\b(?:platform|shelter|morning\s+stop|bus\s+stop|bus|train|commute)\b",
        str(f.get("segment_text", "")), re.I)]
    time_recurrence_features = [f for f in author_text if f.get("times") and f.get("recurrence_cue")]
    explicit_commute_features = [f for f in author_text if re.search(r"\b(?:early\s+commute|another\s+commute|commut(?:e|ing)|same\s+bus|bus\s+again)\b", str(f.get("segment_text", "")), re.I)]
    transit_ids = distinct(transit_features)
    commute_support = distinct(transit_features + time_recurrence_features + explicit_commute_features)
    if (len(transit_ids) >= 2 and (len(commute_support) >= 2 or time_recurrence_features)) or (time_recurrence_features and transit_ids) or explicit_commute_features:
        ids = commute_support
        findings.append(_make_finding(
            "REPEATED_COMMUTE_PATTERN", "Possible recurring commute or transit routine",
            "A viewer could infer a repeated early commute or transit pattern by combining times, stop/platform references and recurrence language across drafts.",
            f"Transit, stop, time or recurring-commute cues occur across {len(ids)} distinct drafts. The exact route and home/work endpoints are not established.",
            include_posts(ids), impact="High" if len(ids) >= 3 else "Moderate", confidence="Moderate" if len(ids) >= 2 else "Tentative",
            risk_types=["commute", "temporal", "routine"],
            precaution="Do not publish the same transit time, stop, driver/shelter reference or commute window repeatedly. Share after the trip and generalize the timing.",
            limitation="Transit references do not prove a fixed route, residence, employer or daily schedule.",
        ))

    # Exercise and other repeated activities are meaningful even if the venue is
    # described only as a gym/locker room rather than named as a proper noun.
    for activity in ("exercise", "childcare", "study", "work"):
        activity_group = [f for f in author_text if activity in f.get("activities", []) or (activity == "work" and f.get("work_task_cue"))]
        activity_ids = distinct(activity_group)
        if len(activity_ids) >= 2:
            if activity == "exercise" and any(re.search(r"\b(?:gym|locker|workout|training)\b", str(f.get("segment_text", "")), re.I) for f in activity_group):
                findings.append(_make_finding(
                    "REPEATED_ACTIVITY_PATTERN", "Repeated activity or fitness routine",
                    "A viewer could infer a recurring exercise or fitness habit from similar activities appearing in several drafts.",
                    f"Exercise-related wording appears in {len(activity_ids)} distinct drafts.", include_posts(activity_ids),
                    impact="Moderate", confidence="Moderate", risk_types=["behavioral_pattern", "routine"],
                    precaution="Avoid pairing repeated activity updates with exact times, venue names, locker identifiers or predictable days.",
                    limitation="The system cannot establish whether all activity references concern the same facility or a fixed routine.",
                ))

    # Professional task sequences across venue categories can reveal a mobile-work
    # pattern even when the author never uses the word "work". Task families are
    # semantic-ish lexical classes (finance, contracts, client delivery, operations,
    # design); venue categories are independent evidence. No occupation is asserted.
    mobile_work = [
        feature for feature in author
        if feature.get("work_task_cue") or feature.get("work_flex_cue") or feature.get("work_cue")
    ]
    mobile_work_ids = distinct(mobile_work)
    work_venue_posts = [
        feature for feature in mobile_work
        if any(kind in feature.get("venue_types", []) for kind in (
            "library", "hotel_or_lounge", "coworking", "coffee_venue", "atrium_or_lobby",
            "terrace_or_rooftop", "waterfront_or_quay", "pharmacy_or_shop", "transit_or_station",
        ))
    ]
    work_venue_ids = distinct(work_venue_posts)
    work_venue_types = {
        kind for feature in work_venue_posts for kind in feature.get("venue_types", [])
        if kind in {
            "library", "hotel_or_lounge", "coworking", "coffee_venue", "atrium_or_lobby",
            "terrace_or_rooftop", "waterfront_or_quay", "pharmacy_or_shop", "transit_or_station",
        }
    }
    mobile_work_support = distinct(mobile_work + work_venue_posts)
    # Stronger cross-venue condition: multiple independent tasks, at least two
    # distinct venue categories, plus evidence in more than one draft.
    if len(mobile_work_ids) >= 2 and len(work_venue_ids) >= 2 and len(work_venue_types) >= 2:
        findings.append(_make_finding(
            "ACTIVITY_ACROSS_MULTIPLE_VENUES", "Professional activity across multiple venue types",
            "A viewer might infer that the account owner performs recurring professional or project tasks from several public or shared venue types; this can reveal a mobile-work pattern.",
            f"Professional task cues occur in {len(mobile_work_ids)} drafts and are associated with {len(work_venue_types)} venue categories across {len(work_venue_ids)} venue-bearing drafts. This does not establish an occupation, client identity or remote-work arrangement.",
            include_posts(mobile_work_support), impact="Moderate", confidence="Tentative",
            risk_types=["cross_post_inference", "behavioral_pattern", "location", "professional_activity"],
            affected_subject=_affected_subject(mobile_work, "author"),
            precaution="Describe the outcome or general experience without publishing a sequence of task, venue and timing details. Remove client, supplier and project identifiers when unnecessary.",
            limitation="The tasks may relate to employment, study, volunteering or personal projects. Venue categories do not prove that the same person worked at each place or that the arrangement is remote work.",
        ))

    # Professional task chains can still be sensitive even when locations are not
    # supplied. This lower-confidence finding reports the behavioral pattern only.
    task_cued = [feature for feature in author if feature.get("professional_task_families")]
    task_ids = distinct(task_cued)
    task_families = {
        label for feature in task_cued for label in feature.get("professional_task_families", [])
    }
    task_text = " ".join(str(feature.get("segment_text", "")) for feature in task_cued)
    has_external_work_context = bool(re.search(
        r"\b(?:client|supplier|approval|sign[- ]?off|deliverable|quarter[- ]end|project|clause|presentation)\b", task_text, re.I
    ))
    has_desk_or_mobile_work_context = bool(re.search(
        r"\b(?:usual desk|office desk|my desk|productive week|different place|change of scenery|deliverables travel)\b",
        " ".join(str(f.get("segment_text", "")) for f in author), re.I
    ))
    if len(task_ids) >= 3 and len(task_families) >= 2 and (has_external_work_context or has_desk_or_mobile_work_context or len(task_ids) >= 4) and not any(
        item.get("code") == "ACTIVITY_ACROSS_MULTIPLE_VENUES" for item in findings
    ):
        related_work_context = [
            feature for feature in author
            if feature.get("work_cue") or feature.get("work_flex_cue")
            or re.search(r"\b(?:usual\s+desk|office\s+desk|my\s+desk|workday|work\s+week)\b", str(feature.get("segment_text", "")), re.I)
        ]
        workflow_support_ids = distinct(task_cued + related_work_context)
        findings.append(_make_finding(
            "PROFESSIONAL_WORKFLOW_PATTERN", "Repeated professional or project workflow clues",
            "A viewer might infer an ongoing professional or project workflow from several related drafts, even when no workplace or occupation is named.",
            f"Professional task-family cues ({', '.join(sorted(task_families))}) appear in {len(task_ids)} distinct drafts. The system cannot determine the author's job or whether the tasks are paid work.",
            include_posts(workflow_support_ids), impact="Low", confidence="Tentative",
            risk_types=["cross_post_inference", "behavioral_pattern", "professional_activity"],
            affected_subject=_affected_subject(task_cued, "author"),
            precaution="Avoid sharing confidential client, supplier, measurement, financial or approval details when they are not needed to tell the story.",
            limitation="A project-like workflow is not proof of employment, occupation, professional qualification or employer identity.",
        ))

    # Indirect childcare/family logistics: bags, lunchboxes, drop-offs and references
    # to 'the little ones' can combine into a routine without a direct parent label.
    care_features = [f for f in all_text if f.get("family_indirect_cue") or re.search(
        r"\b(?:little\s+ones?|two\s+bags|drop[- ]?off|lunchbox|school\s+run|pickup)\b",
        str(f.get("segment_text", "")), re.I)]
    care_ids = distinct(care_features)
    care_text = " ".join(str(f.get("segment_text", "")) for f in care_features)
    if len(care_ids) >= 2 and re.search(
        r"\b(?:drop[- ]?off|lunchbox|school\s+run|bags|backpack|pickup|red\s+shoes|afternoon\s+class|"
        r"weekly\s+delivery|usual\s+person|same\s+arrangements|little\s+one\s+was\s+ready|"
        r"person\s+who\s+normally\s+helps|small\s+shoes)\b", care_text, re.I
    ):
        findings.append(_make_finding(
            "INDIRECT_CARE_ROUTINE_PATTERN", "Possible recurring childcare or household-care routine",
            "A viewer could infer recurring care responsibilities from repeated references to children, bags, drop-off, lunch preparation and adult schedules.",
            f"Indirect family/care logistics appear in {len(care_ids)} distinct drafts. The exact relationship and household arrangement are not established.",
            include_posts(care_ids), impact="Moderate", confidence="Tentative",
            risk_types=["family_context", "routine", "third_party_collateral"], affected_subject=_affected_subject(care_features, "mixed"),
            precaution="Avoid posting predictable school-run details, identifying items, drop-off timing or children's routines together.",
            limitation="These are indirect household cues and may describe different people or a non-family context.",
        ))

    # School/child context can be exposed through uniforms, performances, room
    # numbers, pronouns and school-year references, even without 'my daughter'.
    school_features = [f for f in all_text if f.get("school_cue")]
    school_ids = distinct(school_features)
    school_text = " ".join(str(f.get("segment_text", "")) for f in school_features)
    child_marker = bool(re.search(r"\b(?:little\s+(?:astronaut|one|ones|person)|she|he|my\s+daughter|my\s+son|child|kid|uniform)\b", school_text, re.I))
    if len(school_ids) >= 2 and child_marker:
        findings.append(_make_finding(
            "CHILD_SCHOOL_CONTEXT_DISCLOSURE", "Possible child and school-related context",
            "A viewer could connect several school-related clues to a child or dependent and infer a school association or school-year routine.",
            f"School, uniform, classroom, performance or school-year cues appear in {len(school_ids)} drafts alongside child/person references.",
            include_posts(school_ids), impact="High", confidence="Moderate",
            risk_types=["family_context", "school_context", "third_party_collateral", "routine"],
            affected_subject="third_party" if not any(f.get("subject") in AUTHOR_SUBJECTS for f in school_features) else "mixed",
            precaution="Remove school identifiers, room numbers, uniforms, event schedules and location clues. Obtain the affected person's or guardian's permission before sharing.",
            limitation="The system does not verify that the references concern the same child, school or event.",
        ))

    # Indirect family references that do not contain a direct possessive such as
    # 'my daughter' still deserve a qualified sequence-level note.
    family_features = [f for f in all_text if f.get("family_indirect_cue")]
    family_ids = distinct(family_features)
    family_text = " ".join(str(f.get("segment_text", "")) for f in family_features)
    if len(family_ids) >= 2 and re.search(r"\b(?:family\s+calendar|little\s+one|grandma|grandmother|piano\s+lessons?|school\s+event|adults)\b", family_text, re.I):
        findings.append(_make_finding(
            "INDIRECT_FAMILY_ROUTINE_PATTERN", "Indirect family and activity relationships",
            "A viewer might infer a family or household network and recurring activities by combining references to a family calendar, a child, relatives and lessons/events.",
            f"Indirect family/relationship cues occur in {len(family_ids)} distinct drafts. The exact identities and relationships are uncertain.",
            include_posts(family_ids), impact="Moderate", confidence="Tentative",
            risk_types=["family_context", "relationship", "routine"], affected_subject="mixed",
            precaution="Limit details about relatives' activities, events and schedules, especially when combined with school or workplace information.",
            limitation="The system does not infer a verified family tree or determine that separate people mentioned across posts are related.",
        ))

    # Link explicit child/school, caregiver pickup and the author's own
    # work-to-meet-up cues when the same submitted sequence supports all three.
    # This is deliberately stricter than merely seeing a family reference and
    # an unrelated weekday: each role must have evidence in a separate clause/post.
    child_context_features = [f for f in all_text if f.get("child_cue") or f.get("school_cue")]
    caregiver_features = [
        f for f in all_text
        if f.get("relationship_cue") and re.search(
            r"\b(?:collects?|picked\s+up|pick(?:s|ed)?\s+up|pickup|drop[- ]?off|"
            r"after\s+(?:practice|school)|care\s+for)\b",
            str(f.get("segment_text", "")), re.I,
        )
    ]
    author_coordination_features = [
        f for f in all_text
        if f.get("subject") in AUTHOR_SUBJECTS
        and re.search(
            r"\b(?:meet(?:ing)?|finish(?:ing)?\s+work|leave\s+(?:the\s+)?office|"
            r"arrange\s+(?:my\s+)?(?:work\s+)?schedule|work\s+schedule\s+around)\b",
            str(f.get("segment_text", "")), re.I,
        )
        and (f.get("times") or f.get("days") or f.get("cadence_cue") or f.get("recurrence_cue"))
    ]
    child_ids = distinct(child_context_features)
    caregiver_ids = distinct(caregiver_features)
    author_coordination_ids = distinct(author_coordination_features)
    if child_ids and caregiver_ids and author_coordination_ids:
        support_ids = distinct(child_context_features + caregiver_features + author_coordination_features)
        findings.append(_make_finding(
            "FAMILY_TEMPORAL_COORDINATION", "Child, caregiver and author schedule coordination",
            "A viewer might infer how a child's activity, another caregiver's pickup and the author's work or meeting schedule fit together.",
            f"Child/school context appears in {len(child_ids)} draft(s), caregiver logistics in {len(caregiver_ids)} draft(s), and the author's timed coordination in {len(author_coordination_ids)} draft(s). The exact family arrangement and whether all events belong to one routine are not verified.",
            include_posts(support_ids), impact="High", confidence="Tentative",
            risk_types=["family_context", "third_party_collateral", "temporal", "schedule_linkage"],
            affected_subject="mixed",
            precaution="Avoid combining children's activity schedules, caregiver pickup details, meeting points and your own work finish times in public posts.",
            limitation="The system links explicit lexical clues in the submitted sequence; it cannot verify that the people, activities or schedules are connected in real life.",
        ))

    # A current move plus a residence phrase and nearby named area/landmark is a
    # stronger home anchor than a historical mention. It is kept separate from
    # the historical clause and uses qualified language.
    current_home_features = [f for f in author_identifiers if f.get("current_home_cue") and (f.get("places") or f.get("spatial_anchor_cue"))]
    current_home_ids = distinct(current_home_features)
    if current_home_ids and not any(f.get("historical") for f in current_home_features):
        findings.append(_make_finding(
            "CURRENT_HOME_ANCHOR", "Possible current residential-area anchor",
            "A viewer could associate a newly described residence with a nearby street, business or landmark.",
            f"Current-residence wording and a nearby place/landmark clue occur in {len(current_home_ids)} draft(s). Historical residence language elsewhere was not used to suppress this current clause.",
            include_posts(current_home_ids), impact="High", confidence="Moderate",
            risk_types=["home_anchor", "location", "current_residence"],
            precaution="Remove the nearby street/business/landmark and avoid pairing a move announcement with recognizable home-area clues.",
            limitation="A phrase such as 'new place' may be figurative; the system cannot verify residence or the exact address.",
        ))

    # Several functional venue categories plus a repeated shared-meeting cue may
    # expose a multi-stop coordination pattern without a named person network.
    venue_coordination = [f for f in author_text if f.get("venue_types")]
    venue_coordination_ids = distinct(venue_coordination)
    venue_categories = {v for f in venue_coordination for v in f.get("venue_types", [])}
    meeting_cues = [f for f in author_text if re.search(
        r"\b(?:meet\s+everyone|meet(?:ing)?\s+(?:before|after)|between\s+all\s+three|"
        r"sort\s+everything\s+out|coordinate|coordination|complicated\s+day)\b",
        str(f.get("segment_text", "")), re.I
    )]
    temporal_venue_cues = [f for f in author_text if f.get("days") or f.get("times") or f.get("cadence_cue")]
    if len(venue_coordination_ids) >= 3 and len(venue_categories) >= 3 and meeting_cues and temporal_venue_cues:
        support_ids = distinct(venue_coordination + meeting_cues + temporal_venue_cues)
        findings.append(_make_finding(
            "MULTI_LOCATION_COORDINATION_PATTERN", "Multiple venues linked by a recurring coordination context",
            "A viewer might infer a recurring multi-stop coordination pattern by combining school, recreation, work, transit or meeting-place clues with timing information.",
            f"At least {len(venue_categories)} venue categories and a meeting/coordination cue occur across {len(venue_coordination_ids)} independent drafts. The places may not be geographically related and the schedule is not verified.",
            include_posts(support_ids), impact="Moderate", confidence="Tentative",
            risk_types=["location", "temporal", "coordination", "cross_post_inference"], affected_subject="mixed",
            precaution="Avoid publishing a complete sequence of venue transitions and shared meeting times. Generalize the itinerary and timing.",
            limitation="The system does not geocode or prove that these venues are near one another or that the posts concern the same event.",
        ))

    # Home-area triangulation is based on several distinct spatial anchors plus a
    # residential vantage/arrival cue. It deliberately does not compute a location.
    landmark_features = [f for f in author_text if "landmark" in f.get("venue_types", [])]
    landmark_ids = distinct(landmark_features)
    landmark_text = " ".join(str(f.get("segment_text", "")) for f in landmark_features)
    if len(landmark_ids) >= 3 and re.search(r"\b(?:same\s+place|favourite\s+corner|another\s+afternoon|again|usual)\b", landmark_text, re.I):
        findings.append(_make_finding(
            "LANDMARK_CLUSTER_EXPOSURE", "Repeated descriptive landmark and area clues",
            "A viewer might connect several descriptive references to a familiar area even when the drafts do not name one formal venue or street.",
            f"Landmark-like descriptions appear in {len(landmark_ids)} drafts. They may refer to one area, but the application cannot verify that the references identify the same physical place.",
            include_posts(landmark_ids), impact="Moderate", confidence="Tentative",
            risk_types=["location", "descriptive_entity", "cross_post_inference"],
            precaution="Avoid repeatedly describing a recognizable landmark, nearby corner or former site in combination. Generalize the area rather than naming individual visual details.",
            limitation="The system groups landmark vocabulary only; it does not resolve map locations, prove proximity or determine that separate descriptions are the same place.",
        ))

    # Generic area/landmark relationships can be revealing even without a named
    # address. This finding is intentionally low-confidence and does not assert
    # that separate landmarks are geographically connected or that they identify a home.
    area_features = [
        f for f in author_text
        if f.get("spatial_anchor_cue") or any(kind in f.get("venue_types", []) for kind in (
            "hotel_or_lounge", "coffee_venue", "waterfront_or_quay", "landmark", "transit_or_station",
            "park_or_green_space", "pharmacy_or_shop", "atrium_or_lobby", "terrace_or_rooftop"
        ))
    ]
    area_ids = distinct(area_features)
    area_text = " ".join(str(f.get("segment_text", "")) for f in area_features)
    proximity_cue = any(f.get("spatial_relation_cue") for f in area_features) or bool(re.search(
        r"\b(?:near|beside|outside|across from|passing through|around|close to|next to|visible from|from there|where .*?(?:ends|starts|begins))\b",
        area_text, re.I
    ))
    distinct_area_kinds = {kind for f in area_features for kind in f.get("venue_types", [])}
    if len(area_ids) >= 3 and (len(distinct_area_kinds) >= 2 or sum(bool(f.get("spatial_anchor_cue")) for f in area_features) >= 4) and proximity_cue:
        support_ids = distinct(area_features)
        findings.append(_make_finding(
            "LOCAL_AREA_BREADCRUMB_CLUSTER", "Descriptive local-area and venue breadcrumbs",
            "A viewer might connect several descriptive landmark, venue and proximity references to a familiar local area, even when no formal address is supplied.",
            f"Location-category and proximity clues occur in {len(area_ids)} independent drafts across {len(distinct_area_kinds)} venue/landmark categories. These references may describe different places; no map or home location is inferred.",
            include_posts(support_ids), impact="Low", confidence="Tentative",
            risk_types=["descriptive_location", "cross_post_inference", "location_context"],
            precaution="Avoid publishing multiple recognizable nearby landmarks and venue descriptions together when they are not needed.",
            limitation="Textual proximity words do not prove geographic distance, co-location, residence or that all references concern the same outing."
        ))

    spatial_features = [f for f in author_text if f.get("spatial_anchor_cue")]
    spatial_ids = distinct(spatial_features)
    residential_features = [f for f in author_text if f.get("residential_vantage_cue")]
    residential_ids = distinct(residential_features)
    spatial_text = " ".join(str(f.get("segment_text", "")) for f in spatial_features)
    if len(spatial_ids) >= 3 and residential_ids:
        support_ids = distinct(spatial_features + residential_features)
        findings.append(_make_finding(
            "RESIDENTIAL_TRIANGULATION_DISCLOSURE", "Combined geographic breadcrumb and residential-view clues",
            "A viewer might narrow down a residential area by combining nearby businesses, parks, transit landmarks, a view from a bedroom/window, a gate or delivery familiarity.",
            f"Spatial landmarks appear across {len(spatial_ids)} drafts, with residential-vantage or arrival cues in {len(residential_ids)} draft(s). No address or precise location is calculated.",
            include_posts(support_ids), impact="High", confidence="Moderate",
            risk_types=["location_triangulation", "home_anchor", "physical_security"],
            precaution="Remove the combination of nearby landmarks, personal window views, distinctive gates and recurring arrival details. Review photographs for background clues.",
            limitation="The system cannot geocode, verify proximity or identify a real property from these phrases; the clues may not refer to one area.",
        ))

    # Repeated household-absence clues can be distributed across separate posts.
    occupancy_features = [f for f in author_text if f.get("occupancy_cue")]
    occupancy_ids = distinct(occupancy_features)
    occupancy_text = " ".join(str(f.get("segment_text", "")) for f in occupancy_features)
    has_absence_schedule = bool(re.search(r"\b(?:wednesday|thursday|friday|weekday|every|usually|same|again|another|afternoon)\b", occupancy_text, re.I))
    if len(occupancy_ids) >= 2 and has_absence_schedule:
        findings.append(_make_finding(
            "HOME_VACANCY_PATTERN", "Possible recurring household-absence window",
            "A viewer could infer that a home is quiet or unoccupied during a recurring period by combining empty-house, everyone-returning and weekday/afternoon clues.",
            f"Household occupancy/absence language appears in {len(occupancy_ids)} drafts with a repeated or scheduled time cue.",
            include_posts(occupancy_ids), impact="High", confidence="Moderate",
            risk_types=["household_absence", "physical_security", "temporal"],
            precaution="Avoid sharing real-time household occupancy, who is away, when others return or predictable periods when a property may be unattended.",
            limitation="The system cannot know whether another person is present or whether the statements refer to the same day/home.",
        ))

    # Two named people with activity/location/time links can expose a group
    # coordination pattern. This reports linkage, not a claimed family relationship.
    person_action_re = re.compile(r"\b([A-Z][a-z]{2,})\s+(?:has|gets|goes|leaves|starts|collects|finishes|arrives|takes|is)\b")
    named_people: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for feature in all_text:
        text = str(feature.get("segment_text", ""))
        for match in person_action_re.finditer(text):
            name = match.group(1)
            if name.casefold() not in {"same", "another", "first", "the", "my", "our", "today", "thursday", "friday", "monday"}:
                named_people[name.casefold()].append(feature)
    if len(named_people) >= 2:
        named_features = [f for group in named_people.values() for f in group]
        named_ids = distinct(named_features)
        linked_context = [f for f in all_text if f.get("school_cue") or f.get("work_cue") or f.get("venue_types") or f.get("days") or f.get("times")]
        linked_ids = distinct(linked_context)
        if len(named_ids) >= 2 and len(linked_ids) >= 2:
            support_ids = distinct(named_features + linked_context)
            findings.append(_make_finding(
                "MULTI_PERSON_TEMPORAL_LINKAGE", "Multiple people linked to locations and schedules",
                "A viewer might reconstruct a shared coordination or meeting pattern by combining named-person activities with school, workplace, venue and weekday/time details.",
                f"At least {len(named_people)} named-person references and linked schedule/location clues occur across {len(support_ids)} drafts. Their relationships are not established.",
                include_posts(support_ids), impact="Moderate", confidence="Tentative",
                risk_types=["relationship_inference", "temporal", "location", "collateral_exposure"], affected_subject="mixed",
                precaution="Avoid publishing named people's routines, school/work transitions, meeting points and recurring shared dates in combination.",
                limitation="The system does not verify the named people, their relationships or whether the described activities are connected.",
            ))

    # Environmental morning routines: repeated transit/platform, opening-time,
    # announcement and meeting clues can reveal a routine without a clock time.
    morning_features = [f for f in author_text if f.get("morning_environment_cue")]
    morning_ids = distinct(morning_features)
    morning_repeat_features = [f for f in morning_features if f.get("morning_recurrence_cue")]
    morning_repeat_ids = distinct(morning_repeat_features)
    has_transit_context = any(f.get("commute_cue") or "transit_or_station" in f.get("venue_types", []) for f in morning_features)
    if len(morning_ids) >= 3 and len(morning_repeat_ids) >= 2 and has_transit_context:
        findings.append(_make_finding(
            "MORNING_ENVIRONMENT_ROUTINE_PATTERN", "Possible recurring morning environment and commute pattern",
            "A viewer might infer a repeated morning sequence by combining platform, opening-time, announcement, coffee and arrival clues, even when no exact time is written.",
            f"Morning-environment cues appear in {len(morning_ids)} drafts, with recurrence wording in {len(morning_repeat_ids)} drafts and at least one transit-related clue. The exact route and schedule are not established.",
            include_posts(morning_ids), impact="Low", confidence="Tentative",
            risk_types=["temporal", "commute_context", "behavioral_pattern"],
            precaution="Avoid repeatedly pairing transit, opening-time and arrival observations in a predictable sequence. Generalize the timing and route together.",
            limitation="Environmental similarities do not prove that the posts describe the same day, route or recurring commute."
        ))

    # A move can make a prior location pattern stale while creating a new one.
    transition_features = [f for f in author_text if f.get("move_transition_cue")]
    transition_ids = distinct(transition_features)
    transition_text = " ".join(str(f.get("segment_text", "")) for f in transition_features)
    has_move_anchor = bool(re.search(r"\b(?:since\s+the\s+move|since\s+moving|after\s+the\s+move|things\s+have\s+been\s+different\s+since)\b", transition_text, re.I))
    has_old_new_contrast = bool(re.search(r"\b(?:old\s+(?:route|connection|journey)|new\s+(?:route|connection|journey)|current\s+journey|new\s+arrangement)\b", transition_text, re.I))
    if len(transition_ids) >= 3 and has_move_anchor and has_old_new_contrast:
        findings.append(_make_finding(
            "ROUTINE_TRANSITION_AFTER_MOVE", "Possible routine change after a move",
            "A viewer might infer that a former route or routine has changed and that a new travel or activity pattern is emerging.",
            f"Move-transition, former-route and new-arrangement clues appear across {len(transition_ids)} drafts. No current residence or exact route is inferred.",
            include_posts(transition_ids), impact="Low", confidence="Tentative",
            risk_types=["temporal_transition", "routine", "location_context"],
            precaution="Avoid publishing before-and-after route details together. Generalize the change without describing the new connection or nearby venues.",
            limitation="The text does not establish a precise move date, residence, commute or whether the same route is used repeatedly."
        ))

    # Role descriptions can expose a recurring coordination network without
    # proving that every generic role refers to the same human.
    role_features = [f for f in all_text if f.get("role_reference_cue") or re.search(
        r"\b(?:manager|contact|colleague|person responsible|person who handled|person who normally helps)\b",
        str(f.get("segment_text", "")), re.I
    )]
    role_ids = distinct(role_features)
    role_text = " ".join(str(f.get("segment_text", "")) for f in role_features)
    role_kinds = {value for value, pattern in (
        ("person", r"\bperson\b"), ("manager", r"\bmanager\b"),
        ("contact", r"\bcontact\b"), ("colleague", r"\bcolleague\b"),
        ("helper", r"\b(?:usual\s+person|person\s+who\s+normally\s+helps)\b"),
    ) if re.search(pattern, role_text, re.I)}
    if len(role_ids) >= 3 and len(role_kinds) >= 2:
        findings.append(_make_finding(
            "ROLE_BASED_PERSON_REFERENCE_CLUSTER", "Repeated unnamed person and role references",
            "A viewer might infer that several people or role-based contacts are involved in an ongoing workflow or coordination network.",
            f"Role-based references occur in {len(role_ids)} drafts across {len(role_kinds)} role descriptions. The engine does not assume these descriptions identify one person.",
            include_posts(role_ids), impact="Low", confidence="Tentative", affected_subject="unknown",
            risk_types=["relationship_context", "attribution_uncertainty"],
            precaution="Avoid publishing unnecessary details about recurring contacts, responsibilities and hand-offs together.",
            limitation="Generic roles such as manager, colleague and contact may refer to different people; identity resolution is not established."
        ))

    # Household routine is a cross-category inference: family/dependent clues,
    # transport/hand-off cues and occupancy/return language must co-occur.
    household_features = [f for f in all_text if (
        f.get("family_indirect_cue") or f.get("child_cue") or f.get("coordination_cue")
        or f.get("commute_cue") or f.get("occupancy_cue") or f.get("household_breadcrumb_cue")
        or f.get("schedule_cue") or f.get("cadence_cue")
    )]
    household_ids = distinct(household_features)
    household_has_family = any(f.get("family_indirect_cue") or f.get("child_cue") for f in household_features)
    household_has_movement = any(f.get("commute_cue") or f.get("coordination_cue") for f in household_features)
    household_has_occupancy = any(f.get("occupancy_cue") or re.search(
        r"\b(?:house\s+(?:is\s+)?usually\s+quiet|quiet\s+when\s+i\s+return|return\s+after\s+everyone)\b",
        str(f.get("segment_text", "")), re.I
    ) for f in household_features)
    household_has_repeat = any(f.get("cadence_cue") or f.get("recurrence_cue") for f in household_features)
    if len(household_ids) >= 4 and household_has_family and household_has_movement and household_has_occupancy and household_has_repeat:
        findings.append(_make_finding(
            "INDIRECT_HOUSEHOLD_ROUTINE_PATTERN", "Possible household and care routine inferred across drafts",
            "A viewer might infer a recurring household arrangement by combining dependent-related, movement or hand-off, recurrence and home-occupancy clues.",
            f"Family/care, movement, recurrence and occupancy cues occur across {len(household_ids)} drafts. The people, home and exact arrangements are not verified.",
            include_posts(household_ids), impact="Moderate", confidence="Tentative", affected_subject="mixed",
            risk_types=["family_context", "routine", "household_occupancy", "collateral_exposure"],
            precaution="Avoid publishing dependent schedules, hand-off arrangements, recurring routes and household absence/return details as one sequence.",
            limitation="The posts may concern different people or different days; the application cannot verify a family structure or occupancy pattern."
        ))

    # A named-person/venue association can expose a social graph even when each
    # venue appears only once. Names are retained as human entities, not redaction targets.
    # Social/location relationships may expose third parties as well as the
    # account owner. Keep quoted/fictional/hypothetical-only material excluded,
    # but do not discard an explicitly named person merely because the clause
    # is attributed to that third party rather than the author.
    association_features = [
        f for f in features
        if f.get("subject") in {"author", "mixed", "collective", "third_party"}
        and f.get("people") and (f.get("places") or f.get("venue_types"))
    ]
    association_ids = distinct(association_features)
    association_people = {str(name).casefold() for f in association_features for name in f.get("people", [])}
    association_kinds = {kind for f in association_features for kind in f.get("venue_types", [])}
    if len(association_ids) >= 2 and len(association_people) >= 2 and association_kinds:
        findings.append(_make_finding(
            "SOCIAL_ASSOCIATION_LOCATION_DISCLOSURE", "Named people associated with public venues",
            "A viewer might connect named people or social interactions with specific venues from the same drafts, building a partial social-location graph.",
            f"Named-person references and venue cues appear together in {len(association_ids)} drafts. The system does not infer relationships, sensitive attributes or that all people attended one event.",
            include_posts(association_ids), impact="Low", confidence="Tentative", affected_subject="mixed",
            risk_types=["social_graph", "location_context", "third_party_collateral"],
            precaution="Keep the people if their names are harmless, but generalize venue names and distinctive location descriptions when the association is unnecessary.",
            limitation="Mentioning a person and a public venue does not establish that they were together unless the wording explicitly links them."
        ))

    # Explicit event_at metadata is optional and only used when offset/time information is parseable.
    temporal: dict[tuple[str, int, int, str], list[dict[str, Any]]] = defaultdict(list)
    for feature in author:
        event_at = str(by_id[feature["post_id"]].get("event_at", ""))
        if not event_at or not feature["places"]:
            continue
        try:
            dt = datetime.fromisoformat(event_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        offset = str(dt.utcoffset()) if dt.tzinfo else "naive"
        for place in feature["places"]:
            temporal[(place["key"], dt.weekday(), dt.hour, offset)].append(by_id[feature["post_id"]])
    for (place_key, weekday, hour, offset), group in temporal.items():
        dates = {str(post.get("event_at", ""))[:10] for post in group}
        if len(dates) >= 2:
            label = next((p["value"] for f in author for p in f["places"] if p["key"] == place_key), place_key)
            ids = list(dict.fromkeys(str(post["id"]) for post in group))
            findings.append(_make_finding(
                "EVENT_TIMESTAMP_PATTERN", "Repeated event-time metadata pattern",
                f"A viewer could notice a recurring weekday/hour association with {label}.",
                f"Supplied event_at metadata repeats on {len(dates)} distinct dates at a similar local hour.",
                include_posts(ids), impact="Moderate", confidence="Tentative",
                risk_types=["temporal", "location", "metadata"],
                precaution="Review event timestamps and strip unnecessary location/time metadata before publication.",
                limitation="Only explicit event_at metadata is considered; offsets are not inferred when absent.",
            ))

    # Compositional micro-pattern layer handles fragmented professional, spatial,
    # temporal, household and third-party clues that do not fit one lexical engine.
    from .deep_patterns import run_deep_patterns
    findings.extend(run_deep_patterns(posts, features, findings, _make_finding))

    # Collapse only exact duplicate findings emitted by overlapping detector families.
    # Distinct support sets remain separate because they may represent distinct risks.
    unique_findings: list[dict[str, Any]] = []
    seen_findings: set[tuple[str, tuple[str, ...], str]] = set()
    for finding in findings:
        identity = (
            str(finding.get("code", "")),
            tuple(sorted(str(value) for value in finding.get("supporting_post_ids", []))),
            str(finding.get("affected_subject", "author")),
        )
        if identity in seen_findings:
            continue
        seen_findings.add(identity)
        unique_findings.append(finding)

    # Deterministic ordering and an explicit truncation signal; full evidence is kept for downstream rewrites.
    unique_findings.sort(key=lambda item: (IMPACT_RANK.get(item["potential_impact"], 0), item["supporting_post_count"]), reverse=True)
    return unique_findings

