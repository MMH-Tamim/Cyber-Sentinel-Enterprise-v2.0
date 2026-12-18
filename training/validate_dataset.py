"""Validate an annotated multi-label CSV before any training run.

Expected columns: post_id,text,labels,group_id,source_type,consent_basis
Labels are separated by | and must come from LABELS below.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

LABELS = {"none", "location", "exact_address", "contact", "routine", "home_anchor", "work_anchor", "family_context", "child_routine", "travel_absence", "third_party", "cross_post_work", "professional_workflow", "indirect_coordination", "residential_breadcrumbs", "shared_account", "entity_ambiguity", "context_mix", "professional_micro_workflow", "local_area_breadcrumbs", "subject_attribution", "household_environment", "context_time_transition", "entity_role_collisions", 'micro_professional_sequence', 'environmental_commute', 'route_transition', 'dependent_event_coordination', 'spatial_relation_chain', 'functional_venue_aliases', 'third_party_routine', 'multi_role_coordination', 'contextual_entity_disambiguation', 'household_occupancy', 'contextual_authorship_switching'}


def validate(path: Path, target_posts: int = 50_000, *, target_rows: int | None = None) -> dict:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"sequence_id", "text", "labels", "group_id", "source_type", "consent_basis"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            missing = sorted(required - set(reader.fieldnames or []))
            raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")
        rows = list(reader)
    if not rows:
        raise ValueError("Dataset contains no records.")
    label_counts: Counter[str] = Counter()
    label_groups: dict[str, set[str]] = defaultdict(set)
    seen_text: set[str] = set()
    duplicate_count = 0
    empty_count = 0
    missing_consent = 0
    group_ids: set[str] = set()
    template_ids: set[str] = set()
    template_groups: dict[str, set[str]] = defaultdict(set)
    invalid_post_counts = 0
    total_posts = 0
    for number, row in enumerate(rows, start=2):
        text = (row.get("text") or "").strip()
        group_id = (row.get("group_id") or "").strip()
        template_id = (row.get("template_id") or "").strip()
        consent = (row.get("consent_basis") or "").strip()
        if not text:
            empty_count += 1
            continue
        if not group_id:
            raise ValueError(f"Row {number} has no group_id; group-level train/test separation is required.")
        if not consent:
            missing_consent += 1
        group_ids.add(group_id)
        if template_id:
            template_ids.add(template_id)
            template_groups[template_id].add(group_id)
        raw_post_count = (row.get("post_count") or "").strip()
        try:
            # If the optional post_count column is blank, infer the number of
            # draft blocks from the documented blank-line sequence format.
            post_count = int(raw_post_count) if raw_post_count else len(
                [block for block in re.split(r"\n\s*\n", text) if block.strip()]
            )
            if post_count < 1:
                invalid_post_counts += 1
            else:
                total_posts += post_count
        except (TypeError, ValueError):
            invalid_post_counts += 1
        normalized = re.sub(r"\W+", " ", text.casefold()).strip()
        if normalized in seen_text:
            duplicate_count += 1
        seen_text.add(normalized)
        labels = {label.strip() for label in (row.get("labels") or "").split("|") if label.strip()}
        unknown = labels - LABELS
        if unknown:
            raise ValueError(f"Row {number} contains unknown labels: {', '.join(sorted(unknown))}")
        if not labels:
            raise ValueError(f"Row {number} has no label. Use an explicit 'none' annotation outside the training labels or exclude it.")
        for label in labels:
            label_counts[label] += 1
            label_groups[label].add(group_id)
    target_reached = len(rows) >= target_rows if target_rows is not None else total_posts >= target_posts
    return {
        "rows": len(rows), "total_posts_in_sequences": total_posts,
        "target_posts": target_posts,
        "legacy_target_rows": target_rows,
        "target_reached": target_reached,
        "unique_groups": len(group_ids), "unique_template_families": len(template_ids),
        "sequence_rows": len(rows),
        "template_ids_mapping_to_multiple_groups": sum(1 for groups in template_groups.values() if len(groups) > 1),
        "invalid_post_count_rows": invalid_post_counts, "empty_text_rows": empty_count,
        "duplicate_normalized_text_rows": duplicate_count, "rows_missing_consent_basis": missing_consent,
        "label_counts": dict(sorted(label_counts.items())),
        "label_group_counts": {label: len(groups) for label, groups in sorted(label_groups.items())},
        "known_labels": sorted(LABELS),
        "review_required": bool(empty_count or duplicate_count or missing_consent or invalid_post_counts or not target_reached),
        "note": "Each row is a multi-post sequence. target_posts is measured from summed post_count, not CSV rows. Counts are quality-control signals, not evidence of representativeness or label validity. Keep both group_id and template_id disjoint across model partitions.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Cyber Sentinel Enterprise v2.0 research annotations.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--target-posts", type=int, default=50_000, help="Minimum total individual draft texts across all sequences.")
    parser.add_argument("--target-rows", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = validate(args.dataset, target_posts=args.target_posts, target_rows=args.target_rows)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
