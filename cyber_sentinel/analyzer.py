"""Orchestrates the complete v2.0 analysis pipeline and bounded evidence graph."""
from __future__ import annotations

from time import perf_counter
import hashlib
import re
from typing import Any

from . import ENGINE_VERSION, __version__
from .config import MAX_GRAPH_EDGES, MAX_GRAPH_NODES, MAX_FINDINGS, PRODUCT_NAME
from .context import classify_sequence
from .engines import run_engines
from .extractors import extract_features
from .normalization import normalize_posts
from .recommendations import build_recommendations
from .scoring import score_findings

LIMITATIONS = [
    "This release uses transparent English-centered rules and lexical patterns. It is not a trained language model or a guarantee of privacy.",
    "No finding does not prove a draft is safe. Unrecognized wording, names, nicknames, languages, cultural context and indirect clues can be missed.",
    "The application does not inspect image pixels, run OCR, extract EXIF, analyze audio/video, geocode addresses or verify a person's identity.",
    "It cannot retrieve prior posts, audience lists, follower knowledge, platform privacy settings or content not supplied by the user.",
    "Context and subject attribution are clause-level heuristics. Sarcasm, complex quotations, shared accounts and ambiguous pronouns can remain uncertain.",
    "Risk scores are screening priorities, not probabilities that a viewer will identify, locate or harm anyone.",
    "Only analyze information you own or are authorized to review. Review third-party disclosures carefully and remove imported files when no longer needed.",
]


def _build_graph(
    posts: list[dict[str, Any]],
    features: list[dict[str, Any]],
    findings: list[dict[str, Any]],
    *,
    findings_offset: int = 0,
) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = [{"id": f"POST:{post['id']}", "type": "post", "label": str(post["id"])} for post in posts]
    edges: list[dict[str, Any]] = []
    edge_keys: set[tuple[str, str, str, str]] = set()
    included = {node["id"] for node in nodes}
    truncated = False
    # Preserve all post nodes first; findings are more valuable to explain than an unbounded place catalogue.
    for index, finding in enumerate(findings, start=findings_offset + 1):
        node_id = f"HYPOTHESIS:{index}"
        if len(nodes) >= MAX_GRAPH_NODES:
            truncated = True
            break
        nodes.append({"id": node_id, "type": "hypothesis", "label": finding["category"], "evidence_strength": finding["evidence_strength"]})
        included.add(node_id)
        for post_id in finding.get("supporting_post_ids", []):
            source = f"POST:{post_id}"
            edge_key = (source, node_id, "SUPPORTS", "")
            if source in included and edge_key not in edge_keys:
                if len(edges) < MAX_GRAPH_EDGES:
                    edges.append({"source": source, "target": node_id, "relation": "SUPPORTS"})
                    edge_keys.add(edge_key)
                else:
                    truncated = True
    place_nodes: dict[str, str] = {}
    for feature in features:
        # Do not draw fictional, hypothetical, unknown or historical-only segments
        # as if they were current personal location disclosures.
        if feature.get("subject") not in {"author", "mixed", "collective", "third_party"}:
            continue
        source = f"POST:{feature['post_id']}"
        if source not in included:
            continue
        typed_entities = [
            ("place", str(place["key"]), str(place["value"]))
            for place in feature.get("places", [])
        ]
        typed_entities.extend(("person", str(value).casefold(), str(value)) for value in feature.get("people", []))
        typed_entities.extend(("organization", str(value).casefold(), str(value)) for value in feature.get("organizations", []))
        for entity_type, entity_key, label in typed_entities:
            node_id = f"{entity_type.upper()}:{entity_key}"
            if node_id not in included:
                if len(nodes) >= MAX_GRAPH_NODES:
                    truncated = True
                    continue
                nodes.append({"id": node_id, "type": entity_type, "label": label})
                included.add(node_id)
            edge_key = (source, node_id, f"MENTIONS_{entity_type.upper()}", str(feature["subject"]))
            if edge_key not in edge_keys:
                if len(edges) < MAX_GRAPH_EDGES:
                    edges.append({"source": source, "target": node_id, "relation": f"MENTIONS_{entity_type.upper()}", "subject": feature["subject"]})
                    edge_keys.add(edge_key)
                else:
                    truncated = True
    if len(edges) > MAX_GRAPH_EDGES:
        edges = edges[:MAX_GRAPH_EDGES]
        truncated = True
    return {"nodes": nodes, "edges": edges, "node_count": len(nodes), "edge_count": len(edges), "truncated": truncated}


def _context_notes(contexts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    notes: list[dict[str, Any]] = []
    for context in contexts:
        post_id = context["post_id"]
        for segment in context["segments"]:
            subject = segment["subject"]
            if subject in {"fictional", "hypothetical", "author_historical", "unknown"}:
                notes.append({
                    "code": f"{subject.upper()}_SEGMENT_REVIEWED", "severity": "info",
                    "supporting_post_ids": [post_id],
                    "message": f"Post {post_id}: one clause was classified as {subject}; other clauses in the same post were still analyzed independently. {segment['subject_reason']}",
                })
        if context.get("has_unattributed_quote"):
            notes.append({
                "code": "UNATTRIBUTED_QUOTE_REVIEW", "severity": "info", "supporting_post_ids": [post_id],
                "message": f"Post {post_id} contains quoted material without a reliable speaker attribution. Quoted text was not assumed to describe the account owner.",
            })
    return notes


def analyze_posts(
    raw_posts: list[dict[str, Any]],
    *,
    findings_offset: int = 0,
    findings_limit: int | None = MAX_FINDINGS,
    include_recommendations: bool = True,
) -> dict[str, Any]:
    started = perf_counter()
    posts, data_warnings = normalize_posts(raw_posts)
    # Exact-content duplicates are not independent behavioural observations.
    # Keep every input ID for evidence/recommendations, but provide a fingerprint
    # so sequence engines can avoid inflating recurrence counts from copy-paste.
    fingerprint_groups: dict[str, list[str]] = {}
    for post in posts:
        descriptive_fields = ("text", "media_text", "image_text", "image_description")
        descriptive_material = "\n".join(str(post.get(field, "")) for field in descriptive_fields)
        material = "\n".join(str(post.get(field, "")) for field in (
            "text", "media_text", "image_text", "image_description", "place_hint", "event_at"
        ))
        # A metadata-only place_hint is not an exact duplicate post: it may be
        # independently attached context for a separate draft ID. Exact text
        # copies, by contrast, must not inflate recurrence evidence.
        if not any(str(post.get(field, "")).strip() for field in descriptive_fields):
            material += f"\nmetadata-only-post-id:{post['id']}"
        normalized_material = " ".join(material.casefold().split())
        fingerprint = hashlib.sha256(normalized_material.encode("utf-8")).hexdigest()
        post["_content_fingerprint"] = fingerprint
        fingerprint_groups.setdefault(fingerprint, []).append(str(post["id"]))
    duplicate_groups = [ids for ids in fingerprint_groups.values() if len(ids) > 1]
    for ids in duplicate_groups:
        data_warnings.append({
            "code": "DUPLICATE_CONTENT_NOT_INDEPENDENT", "severity": "warning",
            "post_ids": ids,
            "message": f"Identical normalized content appears in {len(ids)} drafts. It is retained for review, but exact copies are not counted as independent behavioural observations.",
        })
    contexts = classify_sequence(posts)
    context_by_id = {str(item["post_id"]): item for item in contexts}
    known_people = {
        " ".join(str(name).casefold().split())
        for context in contexts for name in context.get("identified_person_names", [])
    }
    known_first_names = {name.split()[0] for name in known_people if name}
    features: list[dict[str, Any]] = []
    for post in posts:
        context = context_by_id[str(post["id"])]
        for segment in context["segments"]:
            # Fictional/hypothetical content is retained in context notes but not promoted as a personal fact.
            feature = extract_features(post, segment)
            segment_text = str(segment.get("text", ""))
            sequence_person_mentions: list[str] = []
            place_spans: list[tuple[int, int]] = []
            for place in feature.get("places", []):
                place_value = str(place.get("value", "")).strip()
                if not place_value:
                    continue
                place_spans.extend(
                    match.span() for match in re.finditer(rf"(?<!\w){re.escape(place_value)}(?!\w)", segment_text, re.I)
                )
            for name in context.get("identified_person_names", []):
                if not name:
                    continue
                occurrences = list(re.finditer(rf"(?<!\w){re.escape(str(name))}(?!\w)", segment_text, re.I))
                # A sequence-known human name is not a human mention when this
                # occurrence is only the first token of a venue (e.g. Victoria
                # in "the Victoria building"). Other non-overlapping mentions
                # of the same name in the clause remain eligible.
                if any(not any(start < place_end and end > place_start for place_start, place_end in place_spans)
                       for start, end in (match.span() for match in occurrences)):
                    sequence_person_mentions.append(str(name))
            feature["people"] = list(dict.fromkeys([*feature.get("people", []), *sequence_person_mentions]))
            feature["organizations"] = list(dict.fromkeys(feature.get("organizations", [])))
            features.append(feature)

    # A name explicitly introduced as a person anywhere in this review is a
    # person candidate sequence-wide. Remove it from every place list before
    # entity linking, graph construction or recommendations.
    explicit_organizations = {
        " ".join(str(name).casefold().split())
        for feature in features for name in feature.get("organizations", []) if str(name).strip()
    }
    # Organization typing is sequence-aware: a name identified as a company
    # elsewhere in the same review is not also listed as a human first name.
    for feature in features:
        feature["people"] = [
            name for name in feature.get("people", [])
            if " ".join(str(name).casefold().split()) not in explicit_organizations
        ]
    explicit_people = {
        " ".join(str(name).casefold().split())
        for feature in features for name in feature.get("people", []) if str(name).strip()
    }
    explicit_people_first = {name.split()[0] for name in explicit_people if name}
    for feature in features:
        organization_keys = {
            re.sub(r"[^a-z0-9]+", " ", str(name).casefold()).strip()
            for name in feature.get("organizations", [])
        }
        cleaned_places = []
        for place in feature.get("places", []):
            place_key = " ".join(str(place.get("key", "")).casefold().split())
            if place_key in explicit_people or (len(place_key.split()) == 1 and place_key in explicit_people_first):
                continue
            if place_key in organization_keys:
                continue
            cleaned_places.append(place)
        feature["places"] = cleaned_places
        feature["entity_types"] = {
            "person": list(feature.get("people", [])),
            "place": [str(item["value"]) for item in cleaned_places],
            "organization": list(feature.get("organizations", [])),
            "address": [str(item["value"]) for item in feature.get("addresses", [])],
            "email": list(feature.get("emails", [])),
            "phone": list(feature.get("phones", [])),
            "time": list(feature.get("times", [])),
            "date": list(feature.get("dates", [])),
        }
    all_findings = run_engines(posts, contexts, features)
    entity_alias_links = [
        {"post_id": feature["post_id"], **link}
        for feature in features for link in feature.get("place_alias_links", [])
    ]
    if findings_offset < 0:
        raise ValueError("findings_offset must be zero or greater.")
    if findings_limit is not None and findings_limit < 1:
        raise ValueError("findings_limit must be at least one, or None for an unpaginated local export.")
    shown_findings = all_findings[findings_offset:] if findings_limit is None else all_findings[findings_offset:findings_offset + findings_limit]
    findings_truncated = findings_offset > 0 or findings_offset + len(shown_findings) < len(all_findings)
    score, level = score_findings(all_findings)
    # Recommendations consume the complete findings list, never the capped display list.
    if include_recommendations:
        recommendations = build_recommendations(posts, features, all_findings)
        recommendation_count = len(recommendations)
    else:
        # Every affected post receives one recommendation; count unique IDs without
        # constructing rewrite payloads on findings-only pagination requests.
        recommendation_count = len({
            str(post_id)
            for finding in all_findings
            for post_id in finding.get("supporting_post_ids", [])
        })
        recommendations = []
    graph = _build_graph(posts, features, shown_findings, findings_offset=findings_offset)
    reasoning_context = [
        {
            "post_id": context["post_id"],
            "segments": [
                {"subject": segment["subject"], "subject_confidence": segment["subject_confidence"],
                 "reason": segment["subject_reason"], "quoted": bool(segment.get("quoted"))}
                for segment in context["segments"]
            ],
        }
        for context in contexts
    ]
    context_notes = _context_notes(contexts)
    active_posts = sum(1 for context in contexts if any(segment["subject"] in {"author", "mixed", "collective"} for segment in context["segments"]))
    summary = (
        f"The review identified {len(all_findings)} evidence-linked privacy concern(s) across {len(posts)} draft(s). "
        f"Screening level: {level} ({score}/100). Review every affected subject and recommendation before publishing."
        if all_findings else
        f"No supported pattern was detected across {len(posts)} draft(s). This is not proof that the drafts are safe; review the limitations and each post manually."
    )
    if findings_truncated:
        start = findings_offset + 1 if shown_findings else 0
        end = findings_offset + len(shown_findings)
        summary += f" This page displays findings {start}-{end} of {len(all_findings)}; use the page controls or complete JSON export to review all findings."
    elapsed_ms = round((perf_counter() - started) * 1000, 2)
    return {
        "product": PRODUCT_NAME, "version": __version__, "analysis_version": ENGINE_VERSION,
        "summary": summary, "risk_score": score, "risk_level": level,
        "post_count": len(posts), "active_post_count": active_posts,
        "total_findings_count": len(all_findings), "findings_count": len(shown_findings),
        "findings_offset": findings_offset, "findings_limit": findings_limit,
        "findings_has_previous": findings_offset > 0,
        "findings_has_more": findings_offset + len(shown_findings) < len(all_findings),
        "findings_truncated": findings_truncated, "findings": shown_findings,
        "recommendation_count": recommendation_count,
        "recommendations": recommendations if include_recommendations else [],
        "recommendations_omitted": not include_recommendations,
        "context_notes": context_notes, "data_quality_warnings": data_warnings,
        "sequence_reasoning": {
            "engine": "segment-attribution-relational-reasoner-v2.0", "status": "completed",
            "post_count": len(posts), "post_context": reasoning_context,
            "reasoning_principles": [
                "Context and subject attribution are applied per clause, not globally per post.",
                "Mixed author/family clauses remain visible to both author and collateral-risk analysis.",
                "Historical, fictional and hypothetical clauses do not suppress unrelated current clauses.",
                "Repeated location and activity hypotheses retain all supporting post IDs.",
                "Evidence excerpts and graph visualizations are bounded separately from internal reasoning and recommendations.",
            ],
            "entity_alias_links": entity_alias_links, "organization_alias_links": [],
        },
        "entity_inventory": {
            entity_type: list(dict.fromkeys(
                value for feature in features for value in feature.get("entity_types", {}).get(entity_type, [])
            ))
            for entity_type in ("person", "place", "organization", "address", "email", "phone", "time", "date")
        },
        "evidence_graph": graph,
        "analysis_components": {
            "input_normalization": {"status": "completed", "engine": "input-contract-v2.0"},
            "segment_attribution": {"status": "completed", "engine": "segment-attribution-v2.0"},
            "entity_extraction": {"status": "completed", "engine": "location-contact-activity-v2.0"},
            "cross_post_reasoning": {"status": "completed", "engine": "cross-post-pattern-v2.0"},
            "temporal_reasoning": {"status": "completed", "engine": "temporal-cluster-v2.0"},
            "recommendations": {"status": "completed", "engine": "verified-local-redaction-v2.0"},
            "evidence_graph": {"status": "completed"},
        },
        "performance": {"analysis_ms": elapsed_ms, "features_extracted": len(features)},
        "limitations": LIMITATIONS,
    }
