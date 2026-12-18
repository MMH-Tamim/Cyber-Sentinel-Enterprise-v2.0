"""Compositional micro-pattern reasoning for Cyber Sentinel Enterprise v2.0.

This module combines independent lexical/structural cues across drafts. It does
not claim semantic certainty, infer exact geography, or resolve identities
unless the input supplies an explicit and unambiguous reference.
"""
from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Callable

AUTHOR_SUBJECTS = {"author", "mixed", "collective"}


def run_deep_patterns(
    posts: list[dict[str, Any]],
    features: list[dict[str, Any]],
    existing_findings: list[dict[str, Any]],
    make_finding: Callable[..., dict[str, Any]],
) -> list[dict[str, Any]]:
    by_id = {str(post["id"]): post for post in posts}
    author = [f for f in features if f.get("subject") in AUTHOR_SUBJECTS]
    third_party = [f for f in features if f.get("subject") == "third_party"]
    all_scoped = [f for f in features if f.get("subject") in AUTHOR_SUBJECTS | {"third_party"}]
    existing_codes = {str(f.get("code")) for f in existing_findings}
    findings: list[dict[str, Any]] = []

    def distinct(group: list[dict[str, Any]]) -> list[str]:
        ids: list[str] = []
        seen: set[str] = set()
        for feature in group:
            post_id = str(feature["post_id"])
            post = by_id.get(post_id, {})
            fingerprint = str(post.get("_content_fingerprint", post_id))
            if fingerprint not in seen:
                seen.add(fingerprint)
                ids.append(post_id)
        return ids

    def include(ids: list[str]) -> list[dict[str, Any]]:
        fingerprints = {
            str(by_id[post_id].get("_content_fingerprint", post_id))
            for post_id in ids if post_id in by_id
        }
        return [post for post in posts if str(post.get("_content_fingerprint", post["id"])) in fingerprints]

    def add(code: str, category: str, inference: str, explanation: str, support: list[dict[str, Any]], **kwargs: Any) -> None:
        if code in existing_codes or any(item.get("code") == code for item in findings):
            return
        ids = distinct(support)
        if not ids:
            return
        findings.append(make_finding(code, category, inference, explanation, include(ids), **kwargs))

    # 1) Professional/project micro-patterns across artifact lifecycle stages.
    task_features = [f for f in author if f.get("professional_task_families") or f.get("work_task_cue")]
    task_ids = distinct(task_features)
    task_families = {str(x) for f in task_features for x in f.get("professional_task_families", [])}
    all_author_text = " ".join(str(f.get("segment_text", "")) for f in author)
    desk_context = bool(re.search(
        r"\b(?:usual\s+(?:work)?space|usual\s+desk|workspace|office\s+desk|desk|laptop|"
        r"change\s+of\s+scenery|different\s+building|different\s+places?)\b", all_author_text, re.I
    ))
    if len(task_ids) >= 3 and len(task_families) >= 2 and (desk_context or len(task_ids) >= 4):
        support = task_features + [f for f in author if re.search(
            r"\b(?:usual\s+(?:work)?space|usual\s+desk|workspace|office\s+desk|desk|"
            r"productive\s+week|progressing\s+nicely|change\s+of\s+scenery)\b",
            str(f.get("segment_text", "")), re.I
        )]
        add(
            "PROFESSIONAL_WORKFLOW_PATTERN", "Possible multi-stage professional or project workflow",
            "A viewer might infer an ongoing analytical, review, revision or delivery workflow by combining references to changing documents, figures, requirements and approvals.",
            f"Artifact/task cues from {len(task_families)} task families occur across {len(task_ids)} independent drafts. This does not establish employment, occupation, client identity or paid work.",
            support, impact="Moderate", confidence="Tentative",
            risk_types=["professional_activity", "cross_post_inference", "behavioral_pattern"],
            precaution="Share a general progress update rather than the chain of specific figures, revisions, clauses, approvals and project artifacts.",
            limitation="The same workflow vocabulary can describe study, volunteering or personal projects; no occupation is inferred."
        )

    # 2) Environmental commute: recurring transit context without clock times.
    transit = [f for f in author if re.search(
        r"\b(?:connection|platform|train|bus|station|announcement|driver|route|journey|crossing)\b",
        str(f.get("segment_text", "")), re.I
    )]
    morning = [f for f in author if re.search(
        r"\b(?:morning|before\s+the\s+first\s+meeting|before\s+sunrise|first\s+connection|"
        r"first\s+appointment|first\s+meeting|arrived\s+before)\b", str(f.get("segment_text", "")), re.I
    )]
    recurrence = [f for f in author if re.search(
        r"\b(?:same|again|familiar|usual|routine|identical|another\s+week|every\s+week|"
        r"week\s+after\s+week|regularly|has\s+become\s+a\s+routine)\b", str(f.get("segment_text", "")), re.I
    )]
    if len(distinct(transit)) >= 2 and len(distinct(morning)) >= 2 and len(distinct(recurrence)) >= 2:
        add(
            "ENVIRONMENTAL_COMMUTE_ROUTINE_PATTERN", "Possible commute pattern from environmental clues",
            "A viewer might infer a recurring journey by combining platform, connection, announcement, arrival and morning-routine references, even when no exact clock time is stated.",
            f"Transit cues occur in {len(distinct(transit))} drafts, morning context in {len(distinct(morning))}, and recurring-language cues in {len(distinct(recurrence))}. No precise route or timetable is established.",
            transit + morning + recurrence, impact="Moderate", confidence="Tentative",
            risk_types=["commute", "temporal", "routine", "cross_post_inference"],
            precaution="Avoid publishing a sequence of familiar connections, platforms, arrival context and repeated morning observations.",
            limitation="The posts may describe separate journeys or different routes; no home/work endpoints are inferred."
        )

    # 3) Route transitions: historical/current contrast is not a single routine.
    transition = [f for f in features if f.get("route_transition_cue") or f.get("move_transition_cue")]
    transition_ids = distinct(transition)
    transition_text = " ".join(str(f.get("segment_text", "")) for f in transition)
    old_route = bool(re.search(r"\b(?:old|previous|former|earlier)\s+(?:route|connection|journey)|used\s+to\s+take\b", transition_text, re.I))
    new_route = bool(re.search(r"\b(?:new|current|newer)\s+(?:route|connection|journey|arrangement)|started\s+using\b", transition_text, re.I))
    move_language = bool(re.search(r"\b(?:after\s+moving|since\s+moving|after\s+the\s+move|things\s+changed|new\s+arrangement|getting\s+used\s+to)\b", transition_text, re.I))
    if len(transition_ids) >= 3 and old_route and new_route and move_language:
        add(
            "ROUTE_ROUTINE_TRANSITION_PATTERN", "Possible transition between former and current routines",
            "A viewer might infer that a previously used route or schedule changed and that a new routine is forming.",
            f"Former-route, current-route and adjustment clues occur across {len(transition_ids)} drafts. The prior and current routes are not assumed to share endpoints.",
            transition, impact="Low", confidence="Tentative",
            risk_types=["temporal_transition", "routine", "location_context"], affected_subject="mixed",
            precaution="Avoid describing both old and new routes, timing adjustments and nearby habitual places in the same public sequence.",
            limitation="The text does not establish a residence, move date, commute endpoints or whether the new route is repeated."
        )

    # 4) Dependent-event and care logistics from small fragments.
    care = [f for f in all_scoped if f.get("care_logistics_cue") or f.get("child_cue") or f.get("family_indirect_cue")]
    care_ids = distinct(care)
    care_text = " ".join(str(f.get("segment_text", "")) for f in care)
    has_item = bool(re.search(r"\b(?:shoes|bag|backpack|folder|form|uniform|lunchbox)\b", care_text, re.I))
    has_schedule = bool(re.search(r"\b(?:before\s+(?:monday|dinner|noon)|after\s+the\s+afternoon|next\s+week|early|afternoon|weekend)\b", care_text, re.I))
    has_role = bool(re.search(r"\b(?:someone|person|usual\s+person|another\s+person|collect|sign|handles?|helps?)\b", care_text, re.I))
    if len(care_ids) >= 3 and has_item and has_schedule and has_role:
        add(
            "DEPENDENT_EVENT_COORDINATION_PATTERN", "Possible dependent or household event coordination",
            "A viewer might infer coordinated responsibilities from repeated personal-item, collection, signing, helper and schedule clues.",
            f"Care/logistics cues occur across {len(care_ids)} drafts and include an item, a temporal constraint and role/collection language. The relationship and event are not verified.",
            care, impact="Low", confidence="Tentative", affected_subject="mixed",
            risk_types=["coordination", "schedule", "collateral_exposure"],
            precaution="Avoid combining identifiable belongings, collection responsibilities, helper availability and event timing in public updates.",
            limitation="These fragments may relate to unrelated errands or people; no child or family relationship is asserted."
        )

    # 4b) Appointment/dependency chains can expose coordination even where
    # no child/family identity is supplied. Require a fixed event, a dependent
    # follow-up/collection, a helper availability clue and timing/adjustment.
    event_features = [f for f in all_scoped if f.get("coordination_cue") or re.search(
        r"\b(?:appointment|arrangement|discussion|collected|usual\s+person|help|adjust\s+everything|before\s+dinner|afterward)\b",
        str(f.get("segment_text", "")), re.I
    )]
    event_ids = distinct(event_features)
    event_text = " ".join(str(f.get("segment_text", "")) for f in event_features)
    has_fixed_event = bool(re.search(r"\b(?:first\s+appointment|final\s+discussion|appointment\s+cannot\s+move|fixed\s+appointment)\b", event_text, re.I))
    has_dependency = bool(re.search(r"\b(?:afterward|after\s+the|before\s+dinner|collected|collection|has\s+to\s+happen)\b", event_text, re.I))
    has_helper_change = bool(re.search(r"\b(?:usual\s+person|person\s+who\s+normally|cannot\s+help|unavailable|someone\s+needs)\b", event_text, re.I))
    has_reschedule = bool(re.search(r"\b(?:moved\s+to\s+later|adjust\s+everything|rearrange|change\s+the\s+schedule)\b", event_text, re.I))
    if len(event_ids) >= 4 and has_fixed_event and has_dependency and has_helper_change and has_reschedule:
        add(
            "DEPENDENT_EVENT_COORDINATION_PATTERN", "Possible chain of dependent appointments and hand-offs",
            "A viewer might infer that several appointments or responsibilities depend on one another and on another person's availability.",
            f"Fixed-event, follow-up/collection, helper-availability and schedule-adjustment clues occur across {len(event_ids)} drafts. No family relationship or exact itinerary is inferred.",
            event_features, impact="Low", confidence="Tentative", affected_subject="mixed",
            risk_types=["coordination", "temporal", "relationship_context", "attribution_uncertainty"],
            precaution="Avoid publishing the full chain of fixed appointments, collections, helper availability and schedule changes.",
            limitation="The posts may describe separate events or unrelated people; the system does not establish a family or caregiving relationship."
        )

    # 5) Multi-role event coordination, without collapsing distinct people.
    roles = [f for f in all_scoped if f.get("role_plurality_cue") or re.search(
        r"\b(?:one\s+person|another\s+person|someone|the\s+person\s+responsible|"
        r"same\s+folder|someone\s+will\s+collect|another\s+arrangement)\b",
        str(f.get("segment_text", "")), re.I
    )]
    role_ids = distinct(roles)
    role_text = " ".join(str(f.get("segment_text", "")) for f in roles)
    has_handoff = bool(re.search(r"\b(?:collect|arrangement|folder|office|discussion|arrive|handles?)\b", role_text, re.I))
    has_time = bool(re.search(r"\b(?:morning|later|afterward|after|before|afternoon|dinner|weekend|tomorrow|monday)\b", role_text, re.I))
    if len(role_ids) >= 4 and has_handoff and has_time:
        add(
            "MULTI_ROLE_EVENT_COORDINATION_PATTERN", "Possible multi-person role and event coordination",
            "A viewer might infer that several people have distinct responsibilities in a shared event or hand-off sequence.",
            f"Role descriptions appear in {len(role_ids)} drafts with hand-off and timing language. The system does not assume the role references identify one person or a family.",
            roles, impact="Low", confidence="Tentative", affected_subject="unknown",
            risk_types=["relationship_context", "coordination", "temporal", "attribution_uncertainty"],
            precaution="Avoid publishing a complete sequence of who handles each task, where items go and when hand-offs occur.",
            limitation="Generic role references can describe unrelated people or separate events; identity resolution is not established."
        )

    # 6) Residential environmental breadcrumbs; require more than a landmark.
    environment = [f for f in author if f.get("residential_environment_cue") or f.get("household_environment_cue") or f.get("residential_vantage_cue")]
    environment_ids = distinct(environment)
    environment_text = " ".join(str(f.get("segment_text", "")) for f in environment)
    has_vantage = bool(re.search(r"\b(?:upstairs\s+room|upstairs\s+window|from\s+the\s+room|can\s+be\s+heard\s+from|front\s+entrance|delivery\s+entrance|garden)\b", environment_text, re.I))
    has_environment_mix = sum(bool(re.search(p, environment_text, re.I)) for p in (
        r"\b(?:roadworks|crossing|train\s+noise|announcement)\b",
        r"\b(?:delivery|entrance|parcel|front\s+gate)\b",
        r"\b(?:garden|neighbou?rs?|upstairs|room|window)\b",
    )) >= 2
    if len(environment_ids) >= 3 and has_vantage and has_environment_mix:
        add(
            "RESIDENTIAL_ENVIRONMENT_BREADCRUMB_CLUSTER", "Possible residential-environment exposure from small clues",
            "A viewer might connect recurring infrastructure, delivery, entrance and indoor-vantage observations to a familiar residential environment.",
            f"Environmental details occur across {len(environment_ids)} drafts and include both a vantage/entrance clue and multiple environmental categories. No address or property is inferred.",
            environment, impact="Moderate", confidence="Tentative",
            risk_types=["residential_context", "location_triangulation", "physical_security"],
            precaution="Avoid combining distinctive infrastructure sounds, nearby shops, entrances and views from inside a home.",
            limitation="These details may come from different places or a public building; the application cannot identify a property or prove proximity."
        )

    # 7) Functional venue descriptions that contain no proper noun.
    functional = [f for f in author if f.get("functional_venue_cue") or re.search(
        r"\b(?:collect\s+(?:the\s+)?paperwork|little\s+shop|familiar\s+corner|same\s+entrance|"
        r"person\s+behind\s+the\s+counter|owner\s+near\s+the\s+station)\b",
        str(f.get("segment_text", "")), re.I
    )]
    functional_ids = distinct(functional)
    functional_text = " ".join(str(f.get("segment_text", "")) for f in functional)
    functional_repeat = bool(re.search(r"\b(?:usually|same|familiar|recognized|recognised|return|again|remembered|usual)\b", functional_text, re.I))
    if len(functional_ids) >= 3 and functional_repeat:
        add(
            "RECURRING_FUNCTIONAL_VENUE_PATTERN", "Possible habitual venue described by its function rather than name",
            "A viewer might infer a familiar venue or repeated local stop from references to the same entrance, counter, paperwork collection and recognizable staff.",
            f"Functional venue descriptions occur in {len(functional_ids)} drafts with familiarity or return cues. The descriptions are not proven to identify one business.",
            functional, impact="Moderate", confidence="Tentative",
            risk_types=["repeated_location", "descriptive_entity", "routine"],
            precaution="Generalize the recognizable counter, entrance, service point and repeated collection references when they are not needed.",
            limitation="Functional descriptions can refer to several unrelated businesses; no real-world entity is resolved."
        )

    # 8) Spatial relation chain: several relational clauses, not just landmarks.
    spatial = [f for f in author if f.get("spatial_relation_cue") or re.search(
        r"\b(?:behind|opposite|just\s+beyond|between|across\s+from|visible\s+from|where\s+.{1,45}\b(?:ends|starts|begins))\b",
        str(f.get("segment_text", "")), re.I
    )]
    spatial_ids = distinct(spatial)
    spatial_text = " ".join(str(f.get("segment_text", "")) for f in spatial)
    anchor_kinds = set()
    for label, pattern in (
        ("building", r"\b(?:building|entrance|structure)\b"),
        ("green_space", r"\b(?:park|ground|garden|river\s+path)\b"),
        ("retail", r"\b(?:shop|grocery|bakery|pharmacy)\b"),
        ("transport", r"\b(?:crossing|station|route|entrance)\b"),
        ("sign_or_landmark", r"\b(?:sign|tower|bridge|cinema|clock)\b"),
    ):
        if re.search(pattern, spatial_text, re.I):
            anchor_kinds.add(label)
    if len(spatial_ids) >= 4 and len(anchor_kinds) >= 3:
        add(
            "SPATIAL_RELATION_CHAIN_PATTERN", "Multiple descriptive locations linked by spatial relationships",
            "A viewer might connect several landmarks and services through behind/opposite/beyond/between relationships, narrowing a familiar area even without a street address.",
            f"Spatial relationships occur in {len(spatial_ids)} drafts across {len(anchor_kinds)} anchor categories. No map, coordinates or home location are calculated.",
            spatial, impact="Moderate", confidence="Tentative",
            risk_types=["location_triangulation", "descriptive_location", "cross_post_inference"],
            precaution="Avoid publishing multiple relative-position clues for the same local area. Generalize landmark relationships rather than each individual name.",
            limitation="The system cannot verify that these places are geographically connected or that the descriptions refer to the same area."
        )

    # 9) Third-party routine cluster. Same-person pronoun grouping is permitted
    # only when context.py found one explicit singular discourse antecedent.
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in third_party:
        grouped[str(f.get("subject_ref") or f"post:{f.get('post_id')}")].append(f)
    for subject_ref, group in grouped.items():
        if subject_ref != "third_party:role:singular_person":
            continue
        text = " ".join(str(f.get("segment_text", "")) for f in group)
        has_route = bool(re.search(r"\b(?:taking\s+that\s+route|same\s+route|route\s+for\s+years|commute|journey)\b", text, re.I))
        has_schedule = bool(re.search(r"\b(?:morning\s+schedule|never\s+changes|arrives|every\s+morning|regularly)\b", text, re.I))
        has_observer_or_network = bool(re.search(r"\b(?:owner\s+knows|knows\s+exactly\s+when|family\s+usually\s+meets|meets\s+her\s+afterward)\b", text, re.I))
        group_ids = distinct(group)
        if len(group_ids) >= 3 and has_route and has_schedule and has_observer_or_network:
            add(
                "THIRD_PARTY_ROUTINE_AND_RELATIONSHIP_DISCLOSURE", "Possible third-party routine and social-network disclosure",
                "A viewer might infer another person's recurring route or morning schedule and a related social/family meeting pattern.",
                f"Route, schedule and observer/relationship clues are linked to one singular discourse reference across {len(group_ids)} drafts. The person's identity and relationship are not verified.",
                group, impact="High", confidence="Tentative", affected_subject="third_party",
                risk_types=["third_party_collateral", "routine", "commute", "relationship_context"],
                precaution="Remove another person's recurring route, predictable arrival details and information about who meets them afterward unless you have permission.",
                limitation="Pronoun coreference is tentative and depends on a single explicit antecedent; the system cannot verify the person's identity or real-world routine."
            )

    # 10) Shared account signal can arise from plural verb forms and informal phrasing.
    shared = [f for f in all_scoped if re.search(
        r"\b(?:family\s+account|same\s+profile|shared\s+account|posts?\s+on\s+my\s+behalf|"
        r"someone\s+else\s+(?:posted|wrote)|different\s+people\s+use|not\s+all\s+written\s+by\s+me)\b",
        str(f.get("segment_text", "")), re.I
    )]
    if shared:
        add(
            "ACCOUNT_AUTHORSHIP_AMBIGUITY", "Shared-account or delegated authorship ambiguity",
            "A reviewer cannot safely assume that every post in the sequence was authored by the same real-world person.",
            f"Explicit shared-profile or delegated-posting cues occur in {len(distinct(shared))} drafts. Historical posts require independent author attribution.",
            all_scoped, impact="Moderate", confidence="High", affected_subject="unknown",
            risk_types=["attribution_uncertainty", "third_party_collateral"],
            precaution="Record who authored each draft before combining location, schedule or relationship details. Do not treat the account as one person.",
            limitation="The application cannot establish actual authorship without trusted per-post attribution metadata."
        )

    # 11) Extend cross-venue professional support to contextual venue/routine posts.
    venue_work = [f for f in author if f.get("professional_task_families") and f.get("venue_types")]
    venue_work_ids = distinct(venue_work)
    work_venue_categories = {v for f in venue_work for v in f.get("venue_types", [])}
    work_context = [f for f in author if re.search(
        r"\b(?:same\s+place|same\s+venue|usual\s+cafe|usual\s+meeting|return\s+to|tomorrow|before\s+the\s+meeting)\b",
        str(f.get("segment_text", "")), re.I
    )]
    if len(venue_work_ids) >= 2 and len(work_venue_categories) >= 2:
        support = venue_work + work_context
        existing_mobile = next((x for x in existing_findings if x.get("code") == "ACTIVITY_ACROSS_MULTIPLE_VENUES"), None)
        context_support = [f for f in author if f.get("venue_types") or f.get("work_cue") or f.get("work_flex_cue") or re.search(
            r"\b(?:same\s+place|same\s+venue|usual\s+cafe|usual\s+meeting|return\s+to|tomorrow|before\s+the\s+meeting|"
            r"productive\s+day|change\s+of\s+scenery|usual\s+desk|different\s+building)\b",
            str(f.get("segment_text", "")), re.I
        )]
        expanded_support = venue_work + context_support
        if existing_mobile is not None:
            refreshed = make_finding(
                "ACTIVITY_ACROSS_MULTIPLE_VENUES", "Professional task activity associated with multiple venue types",
                "A viewer might infer that related professional tasks are being carried out across more than one type of venue.",
                f"Professional task cues are associated with {len(work_venue_categories)} venue categories across {len(venue_work_ids)} task-bearing drafts. Related venue/context posts extend the sequence but do not prove a work arrangement.",
                include(distinct(expanded_support)), impact="Moderate", confidence="Tentative",
                risk_types=["professional_activity", "location", "cross_post_inference", "routine"],
                precaution="Generalize the work activity and venue sequence; do not publish recurring places, client tasks and meeting timing together.",
                limitation="The activities may be personal or educational; venues may be unrelated and no occupation is inferred."
            )
            existing_mobile.update(refreshed)
        else:
            add(
                "ACTIVITY_ACROSS_MULTIPLE_VENUES", "Professional task activity associated with multiple venue types",
                "A viewer might infer that related professional tasks are being carried out across more than one type of venue.",
                f"Professional task cues are associated with {len(work_venue_categories)} venue categories across {len(venue_work_ids)} task-bearing drafts. Context posts may extend the routine but do not prove a work arrangement.",
                expanded_support, impact="Moderate", confidence="Tentative",
                risk_types=["professional_activity", "location", "cross_post_inference", "routine"],
                precaution="Generalize the work activity and venue sequence; do not publish recurring places, client tasks and meeting timing together.",
                limitation="The activities may be personal or educational; venues may be unrelated and no occupation is inferred."
            )

    return findings
