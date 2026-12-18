"""Transparent heuristic screening score; not a probability or calibrated model."""
from __future__ import annotations

from typing import Any

BASE = {
    "EXACT_ADDRESS_DISCLOSURE": 94, "THIRD_PARTY_ADDRESS_DISCLOSURE": 76,
    "CURRENT_HOME_ANCHOR": 90, "HOME_VACANCY_DISCLOSURE": 82,
    "DIRECT_CONTACT_DISCLOSURE": 62, "THIRD_PARTY_CONTACT_DISCLOSURE": 58,
    "CHILD_ROUTINE_DISCLOSURE": 76, "THIRD_PARTY_CHILD_ROUTINE_DISCLOSURE": 62,
    "FAMILY_RELATIONSHIP_DISCLOSURE": 56, "THIRD_PARTY_FAMILY_CONTEXT_DISCLOSURE": 46,
    "THIRD_PARTY_ROUTINE_DISCLOSURE": 54, "COLLATERAL_HOME_ABSENCE_DISCLOSURE": 70,
    "WORKPLACE_CONTEXT_DISCLOSURE": 52, "EXPLICIT_ROUTINE_DISCLOSURE": 58,
    "REPEATED_PLACE_TIME_CLUSTER": 48, "REPEATED_COMMUTE_PATTERN": 46, "REPEATED_LOCATION_PATTERN": 42,
    "THIRD_PARTY_LOCATION_ROUTINE_DISCLOSURE": 40,
    "ACTIVITY_ACROSS_MULTIPLE_VENUES": 36, "TRAVEL_ABSENCE_DISCLOSURE": 34,
    "EVENT_TIMESTAMP_PATTERN": 34,
    "RECURRING_DESCRIPTIVE_VENUE": 42, "LANDMARK_CLUSTER_EXPOSURE": 48,
    "REPEATED_ACTIVITY_PATTERN": 42, "INDIRECT_CARE_ROUTINE_PATTERN": 58,
    "CHILD_SCHOOL_CONTEXT_DISCLOSURE": 72, "INDIRECT_FAMILY_ROUTINE_PATTERN": 48,
    "RESIDENTIAL_TRIANGULATION_DISCLOSURE": 78, "HOME_VACANCY_PATTERN": 80,
    "MULTI_PERSON_TEMPORAL_LINKAGE": 52, "FAMILY_TEMPORAL_COORDINATION": 64,
}
LEVELS = {"Low": 1, "Moderate": 2, "High": 3, "Critical": 4}


def score_findings(findings: list[dict[str, Any]]) -> tuple[int, str]:
    if not findings:
        return 0, "Low"
    values = sorted((BASE.get(item.get("code", ""), 20) for item in findings), reverse=True)
    # One major issue dominates; distinct additional issues add a bounded increment.
    score = min(100, round(values[0] + sum(values[1:]) * 0.08))
    impact = max((LEVELS.get(str(item.get("potential_impact", "Low")), 1) for item in findings), default=1)
    if score >= 90 or impact >= 4:
        return score, "Critical"
    if score >= 50 or impact >= 3:
        return score, "High"
    if score >= 25 or impact >= 2:
        return score, "Moderate"
    return score, "Low"
