"""Conservative local redaction suggestions with post-redaction leakage checks."""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

DAY = r"(?:Monday|Mon|Tuesday|Tue|Tues|Wednesday|Wed|Thursday|Thu|Thur|Thurs|Friday|Fri|Saturday|Sat|Sunday|Sun)"
DAY_SEQUENCE_RE = re.compile(rf"\b{DAY}(?:\s*(?:,|/|&|and|-)\s*{DAY})*\b", re.I)
TIME_RE = re.compile(r"\b(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s?(?:a\.?m\.?|p\.?m\.?)\b|\b(?:[01]?\d|2[0-3]):[0-5]\d\b", re.I)
DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:,?\s+\d{4})?)\b", re.I)
CADENCE_RE = re.compile(r"\b(?:every\s+(?:day|weekday|weekend|week|morning|afternoon|evening|night)|daily|weekly|biweekly|regularly|each\s+(?:day|week|morning|evening))\b", re.I)
LANDMARK_DETAIL_RE = re.compile(r"\b(?:old\s+cinema|clock\s+tower|blue\s+clock|water\s+tower|railway\s+station|station\s+square|blue\s+building)\b", re.I)
SPATIAL_DETAIL_RE = re.compile(r"\b(?:bakery|pharmacy|chemist|little\s+park|park|playground|blue\s+gate|bedroom\s+window|water\s+tower|clock\s+tower|blue\s+clock|morning\s+stop|sports\s+centre|sports\s+center|neighbou?rhood|delivery\s+driver|favourite\s+corner)\b", re.I)
TRANSIT_DETAIL_RE = re.compile(r"\b(?:same\s+bus|bus\s+stop|bus|train|platform|shelter|commute|morning\s+stop)\b", re.I)
OCCUPANCY_DETAIL_RE = re.compile(r"\b(?:house\s+(?:is\s+)?(?:completely\s+)?empty|place\s+quiet\s+until\s+everyone\s+gets\s+back|everyone\s+(?:else\s+)?gets\s+(?:back|home)|nobody\s+is\s+around|nobody\s+around|full\s+afternoon\s+to\s+myself|house\s+to\s+myself|peaceful\s+feeling)\b", re.I)
VENUE_DETAIL_RE = re.compile(r"\b(?:coffee\s+(?:shop|place)|little\s+café|little\s+cafe|café|cafe|bakery|barista|coworking\s+space|co-working\s+space|hotel\s+lounge|library|usual\s+\w+\s+spot)\b", re.I)


def _replace(text: str, value: str, replacement: str) -> str:
    if not value:
        return text
    text = re.sub(re.escape(value), replacement, text, flags=re.I)
    compact = re.sub(r"[^A-Za-z0-9]", "", value)
    if 2 <= len(compact) <= 4 and len(compact) == len(value.replace(" ", "")):
        dotted = r"\b" + r"\.\s*".join(re.escape(char) for char in compact) + r"\.?\b"
        text = re.sub(dotted, replacement, text, flags=re.I)
    return text


def _sanitize(text: str, features: list[dict[str, Any]]) -> tuple[str, list[str]]:
    result = text
    addresses = {item["value"] for feature in features for item in feature.get("addresses", [])}
    emails = {value for feature in features for value in feature.get("emails", [])}
    phones = {value for feature in features for value in feature.get("phones", [])}
    places = {value for feature in features for item in feature.get("places", [])
              for value in ([item.get("value", "")] + item.get("aliases", [])) if value}
    times = {value for feature in features for value in feature.get("times", [])}
    dates = {value for feature in features for value in feature.get("dates", [])}
    for value in sorted(addresses, key=len, reverse=True):
        result = _replace(result, value, "[address removed]")
    for value in sorted(emails, key=len, reverse=True):
        result = _replace(result, value, "[email removed]")
    for value in sorted(phones, key=len, reverse=True):
        result = _replace(result, value, "[phone removed]")
    for value in sorted(places, key=len, reverse=True):
        result = _replace(result, value, "[place generalized]")
    for value in sorted(times, key=len, reverse=True):
        result = _replace(result, value, "[time generalized]")
    for value in sorted(dates, key=len, reverse=True):
        result = _replace(result, value, "[date generalized]")

    # Redact whole weekday sequences, not just the first weekday in a list.
    result = DAY_SEQUENCE_RE.sub("[days generalized]", result)
    result = TIME_RE.sub("[time generalized]", result)
    result = DATE_RE.sub("[date generalized]", result)
    result = CADENCE_RE.sub("[frequency generalized]", result)
    result = re.sub(r"\b(?:at|around|about)\s+\[time generalized\]", "at [time generalized]", result, flags=re.I)
    # Generalize ordinal street references such as "on 5th" when a nearby
    # venue reference was part of the finding but did not include the street suffix.
    result = re.sub(r"\bon\s+(?:the\s+)?\d{1,2}(?:st|nd|rd|th)\b", "on [street detail generalized]", result, flags=re.I)
    # Generalize observable physical breadcrumbs and descriptive venues when
    # the corresponding feature actually contributed to a detected finding.
    if any(feature.get("spatial_anchor_cue") or feature.get("residential_vantage_cue") for feature in features):
        result = SPATIAL_DETAIL_RE.sub("[nearby feature generalized]", result)
        result = LANDMARK_DETAIL_RE.sub("[landmark generalized]", result)
    if any("landmark" in feature.get("venue_types", []) for feature in features):
        result = LANDMARK_DETAIL_RE.sub("[landmark generalized]", result)
    if any(feature.get("commute_cue") for feature in features):
        result = TRANSIT_DETAIL_RE.sub("[transit detail generalized]", result)
    if any(feature.get("occupancy_cue") for feature in features):
        result = OCCUPANCY_DETAIL_RE.sub("[occupancy detail generalized]", result)
        result = re.sub(r"\b(?:a\s+few\s+hours\s+alone|time\s+alone)\b", "[personal time generalized]", result, flags=re.I)
    if any("coffee_venue" in feature.get("venue_types", []) for feature in features):
        result = VENUE_DETAIL_RE.sub("[venue generalized]", result)
    if any(feature.get("work_task_cue") and feature.get("venue_types") for feature in features):
        result = VENUE_DETAIL_RE.sub("[work venue generalized]", result)
    result = re.sub(r"\s{2,}", " ", result).strip()

    remaining: list[str] = []
    # Fail closed when common schedule/identifier patterns remain after a rewrite.
    if DAY_SEQUENCE_RE.search(result):
        remaining.append("weekday")
    if TIME_RE.search(result):
        remaining.append("time")
    if DATE_RE.search(result):
        remaining.append("date")
    for value in addresses | emails | phones | places:
        if value and re.search(re.escape(value), result, re.I):
            remaining.append("original identifier")
    if any(feature.get("spatial_anchor_cue") or feature.get("residential_vantage_cue") for feature in features) and SPATIAL_DETAIL_RE.search(result):
        remaining.append("spatial clue")
    if any(feature.get("commute_cue") for feature in features) and TRANSIT_DETAIL_RE.search(result):
        remaining.append("transit clue")
    if any(feature.get("occupancy_cue") for feature in features) and OCCUPANCY_DETAIL_RE.search(result):
        remaining.append("household-occupancy clue")
    if any("coffee_venue" in feature.get("venue_types", []) for feature in features) and VENUE_DETAIL_RE.search(result):
        remaining.append("venue clue")
    if any(feature.get("work_task_cue") and feature.get("venue_types") for feature in features) and VENUE_DETAIL_RE.search(result):
        remaining.append("work-venue clue")
    return result, sorted(set(remaining))


SAFE_REWRITE_BANK: dict[str, tuple[str, ...]] = {
    "mobile_work": (
        "A focused day with meaningful progress.",
        "Glad to have moved a few priorities forward.",
        "A productive day and a welcome change of pace.",
        "Good momentum on the things that matter.",
        "Made steady progress and found time to reset.",
        "A satisfying day of getting things done.",
        "A fresh perspective made today worthwhile.",
        "One step at a time, and progress is progress.",
        "A little variety made for a good day.",
        "Feeling positive about what I accomplished.",
        "A balanced day with plenty to appreciate.",
        "Some good progress and a chance to recharge.",
        "It felt good to make headway on a few priorities.",
        "A useful day, with a fresh perspective along the way.",
        "Glad I made space for focused time and a reset.",
        "A steady, satisfying day from start to finish.",
        "Good things happen when I keep my focus simple.",
        "Today brought a welcome sense of momentum.",
        "Pleased with the progress and ready for a reset.",
        "A thoughtful pace made the day feel worthwhile.",
    ),
    "location": (
        "A refreshing change of pace was just what I needed.",
        "Enjoyed seeing the day from a different perspective.",
        "A pleasant day out with a few moments worth keeping.",
        "Sometimes a change of scenery makes all the difference.",
        "A little variety made the day feel brighter.",
        "Glad I made time for something different.",
        "A good day to slow down and enjoy the moment.",
        "Found a fresh perspective and enjoyed the experience.",
        "A welcome change from the usual rhythm.",
        "Taking in the day one moment at a time.",
        "A simple change of pace can be refreshing.",
        "Today offered a few lovely moments to remember.",
        "A pleasant reset and a different view of the day.",
        "Making room for new experiences is always worthwhile.",
        "A good reminder to enjoy the moment.",
        "Some days are better when I keep things spontaneous.",
        "A calm, refreshing day with plenty to appreciate.",
        "A little time away from routine did me good.",
        "The best moments are often the simplest ones.",
        "A fresh perspective made this day memorable.",
    ),
    "routine": (
        "Keeping a balanced rhythm and taking things as they come.",
        "A steady pace feels good right now.",
        "Making room for what matters, one day at a time.",
        "A little consistency and a little flexibility go a long way.",
        "Taking today as it comes and enjoying the progress.",
        "Finding a healthier balance in the everyday.",
        "A calm approach makes busy days easier.",
        "Making time for myself without overthinking the details.",
        "A good day to focus on balance and wellbeing.",
        "Small steps can make a meaningful difference.",
        "Keeping things simple and moving at a comfortable pace.",
        "A flexible routine leaves more room for good moments.",
        "Feeling good about a steady, balanced day.",
        "A thoughtful pace is better than rushing through everything.",
        "Making progress without sharing every detail.",
        "A little balance makes a busy week feel lighter.",
        "Taking care of what matters and letting the rest wait.",
        "Today was about balance, not the clock.",
        "A steady approach is working well for me.",
        "Choosing a more flexible rhythm feels right.",
    ),
    "family": (
        "A meaningful day with moments worth remembering.",
        "Grateful for the little things that make a day special.",
        "A lovely day filled with good moments.",
        "Making time for the moments that matter.",
        "A day full of warmth and reasons to smile.",
        "Feeling grateful for the people and moments I value.",
        "The simplest moments are often the most meaningful.",
        "A day well spent, with plenty to appreciate.",
        "Holding on to the good moments and keeping the details private.",
        "A little joy goes a long way.",
        "Today brought a few memories I will treasure.",
        "Some moments are best enjoyed rather than documented.",
        "A warm day and a grateful heart.",
        "Finding joy in the moments that matter most.",
        "A good reminder to cherish the present.",
        "Keeping the best parts of the day close.",
        "A thoughtful day with plenty of reasons to be thankful.",
        "A few special moments made today worthwhile.",
        "Some good memories were made today.",
        "A meaningful day, shared in the moment.",
    ),
    "contact": (
        "Keeping in touch through the usual private channels.",
        "Always happy to connect privately with people I know.",
        "A quick note: I appreciate staying connected.",
        "Good conversations are always welcome.",
        "I value thoughtful connections and good conversations.",
    ),
    "general": (
        "A good day, with plenty to appreciate.",
        "Glad to have made the most of the moment.",
        "A little progress and a lot to be grateful for.",
        "Keeping the good moments and leaving out the details.",
        "A positive day, one step at a time.",
        "Today gave me a few reasons to smile.",
        "A simple moment that was worth enjoying.",
        "Feeling good about the day and what it brought.",
        "A fresh start and a positive outlook.",
        "Some things are better kept simple.",
        "A thoughtful day with room to recharge.",
        "A moment to appreciate and then move forward.",
    ),
}


def _profile_for(findings: list[dict[str, Any]], features: list[dict[str, Any]]) -> str:
    codes = {str(item.get("code", "")) for item in findings}
    text = " ".join(str(item.get("segment_text", "")) for item in features)
    has_work_cue = any(item.get("work_task_cue") or item.get("work_cue") or item.get("professional_task_families") for item in features)
    if (any("PROFESSIONAL" in code or "MULTIPLE_VENUES" in code for code in codes) or has_work_cue):
        return "mobile_work"
    if any(token in code for code in codes for token in (
        "COORDINATION", "DEPENDENT_EVENT", "ROLE_BASED", "MULTI_ROLE", "ACCOUNT_AUTHORSHIP"
    )):
        return "coordination"
    if any(token in code for code in codes for token in ("ROUTE", "COMMUTE", "MORNING_ENVIRONMENT")):
        return "routine"
    if any(token in code for code in codes for token in ("CHILD", "FAMILY", "THIRD_PARTY", "INDIRECT_CARE")):
        return "family"
    if any(token in code for code in codes for token in ("ROUTINE", "SCHEDULE", "COMMUTE", "OCCUPANCY")):
        return "routine"
    if any(token in code for code in codes for token in ("CONTACT", "EMAIL", "PHONE")):
        return "contact"
    if any(token in code for code in codes for token in (
        "LOCATION", "ADDRESS", "VENUE", "LANDMARK", "HOME", "WORKPLACE", "AREA", "BREADCRUMB",
        "RESIDENTIAL", "SOCIAL_ASSOCIATION"
    )):
        return "location"
    if re.search(r"\b(?:work|client|contract|proposal|report|figures|feedback)\b", text, re.I):
        return "mobile_work"
    return "general"


def _typed_targets(features: list[dict[str, Any]], findings: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Select risk-relevant targets without confusing a person with a place."""
    codes = {str(item.get("code", "")) for item in findings}
    location_sensitive = any(any(token in code for token in (
        "LOCATION", "ADDRESS", "VENUE", "LANDMARK", "HOME", "WORKPLACE", "COMMUTE", "MULTIPLE_VENUES",
        "AREA", "BREADCRUMB", "RESIDENTIAL", "SOCIAL_ASSOCIATION", "SPATIAL", "FUNCTIONAL_VENUE", "ENVIRONMENT", "ROUTE"
    )) for code in codes)
    professional_sensitive = any("PROFESSIONAL" in code or "MULTIPLE_VENUES" in code for code in codes)
    person_sensitive = any(any(token in code for token in ("CHILD", "FAMILY", "THIRD_PARTY", "RELATION", "PERSON")) for code in codes)
    schedule_sensitive = any(any(token in code for token in ("ROUTINE", "SCHEDULE", "COMMUTE", "CHILD", "OCCUPANCY", "COORDINATION", "DEPENDENT_EVENT", "TRANSITION")) for code in codes)
    contact_sensitive = any(any(token in code for token in ("CONTACT", "EMAIL", "PHONE", "ADDRESS")) for code in codes)
    targets: dict[tuple[str, str], dict[str, str]] = {}
    def add(entity_type: str, value: Any) -> None:
        normalized = str(value or "").strip()
        if normalized:
            targets.setdefault((entity_type, normalized.casefold()), {"type": entity_type, "value": normalized})
    for feature in features:
        if location_sensitive:
            for item in feature.get("addresses", []):
                add("address", item.get("value"))
            for item in feature.get("places", []):
                add("place", item.get("value"))
                for alias in item.get("aliases", []):
                    add("place_alias", alias)
            for value in feature.get("organizations", []):
                add("organization", value)
            for value in feature.get("venue_types", []):
                add("place_category", value)
        if professional_sensitive and (feature.get("work_task_cue") or feature.get("work_flex_cue")):
            for value in feature.get("professional_task_families", []):
                add("professional_task_category", value)
        if person_sensitive:
            for value in feature.get("people", []):
                add("person", value)
        if contact_sensitive:
            for value in feature.get("emails", []):
                add("email", value)
            for value in feature.get("phones", []):
                add("phone", value)
        if schedule_sensitive:
            for value in feature.get("times", []):
                add("time", value)
            for value in feature.get("days", []):
                add("weekday", value)
            for value in feature.get("dates", []):
                add("date", value)
    return sorted(targets.values(), key=lambda item: (item["type"], item["value"].casefold()))


def _contextual_rewrites(source_text: str, profile: str) -> list[str]:
    """Offer a first-choice rewrite matched to the meaning of this individual draft.

    Contextual rewrites preserve harmless intent (progress, enjoyment, reflection)
    while removing the identifying detail or sequence cue. They do not preserve
    the exact factual content when that content is itself the risk.
    """
    text = source_text.casefold()
    if profile == "mobile_work":
        if re.search(r"\b(?:version|copy|draft|comments?|section|wording|another\s+pass|final\s+copy|previous\s+round)\b", text):
            return [
                "A thoughtful update came together today.",
                "A few details needed another careful look.",
                "Glad to see things moving in a positive direction.",
            ]
        if re.search(r"\b(?:reports?|totals?|entries|calculations?|inconsistent|difference|discrepancy)\b", text):
            return [
                "A few details finally came into focus.",
                "A careful review helped clarify the next steps.",
                "Good progress on a challenging set of details.",
            ]
        if re.search(r"\b(?:floor\s+plan|measurements?|material\s+specification|technical\s+drawings?|blueprints?|model|design)\b", text):
            return [
                "The overall concept is coming together nicely.",
                "A few details needed another thoughtful look.",
                "The latest version feels much more complete.",
            ]
        if re.search(r"\b(?:passed\s+inspection|inspection|quality\s+check|batch)\b", text):
            return [
                "A careful review brought a good result.",
                "Pleased with how things came together.",
                "A few important details are now in better shape.",
            ]
        if re.search(r"\b(?:supplier|marked[- ]up\s+terms|terms|agreement|sign[- ]?off|approval)\b", text):
            return [
                "A careful round of refinement is complete.",
                "The next milestone is taking shape.",
                "A few important details are now clearer.",
            ]
        if re.search(r"\b(?:discrepanc(?:y|ies)|quarter[- ]end|reconcil(?:e|ed|ing)|statements?)\b", text):
            return [
                "A few details finally came together today.",
                "A thoughtful review helped bring things into focus.",
                "Glad to have made progress on a complex task.",
            ]
        if re.search(r"\b(?:figures|metrics|numbers|financials|accounts|dashboard|spreadsheet|forecast)\b", text):
            return [
                "Spent some time thinking through a few details.",
                "A thoughtful moment helped put things in perspective.",
                "A few ideas came together nicely today.",
            ]
        if re.search(r"\b(?:revisions?|feedback|edits?|adjustments?)\b", text):
            return [
                "A few thoughtful changes made a difference today.",
                "It was satisfying to see things come together.",
                "A little refinement made the result feel right.",
            ]
        if re.search(r"\b(?:sign[- ]?off|deliverables?|client|supplier|approval)\b", text):
            return [
                "A meaningful milestone is taking shape.",
                "A good conversation helped move things forward.",
                "Pleased with the progress made today.",
            ]
        if re.search(r"\b(?:proposal|contract|agreement|report|presentation)\b", text):
            return [
                "Reached a satisfying milestone today.",
                "Glad to have brought an important task to a close.",
                "A meaningful step forward feels good.",
            ]
        if re.search(r"\b(?:office\s+desk|desk|office)\b", text):
            return [
                "A different rhythm has felt refreshing lately.",
                "Finding a comfortable balance has made a difference.",
                "It has been nice to approach the day differently.",
            ]
        if re.search(r"\b(?:change\s+of\s+scenery|change\s+of\s+pace|productive)\b", text):
            return [
                "A little variety made the day feel fresh.",
                "A new perspective made today enjoyable.",
                "Sometimes a simple change is all it takes.",
            ]
        return [
            "A balanced day with a sense of progress.",
            "Glad to have made the most of today.",
            "A satisfying day with room to recharge.",
        ]
    if profile == "location":
        return [
            "A pleasant moment and a welcome change of pace.",
            "Enjoyed a little variety today.",
            "A refreshing pause made the day brighter.",
        ]
    if profile == "routine":
        return [
            "Taking the day at a comfortable pace.",
            "A flexible rhythm feels right lately.",
            "Making room for balance, one day at a time.",
        ]
    if profile == "coordination":
        return [
            "A few moving parts came together today.",
            "Glad to have found a better rhythm for the day.",
            "Some thoughtful planning made things feel more manageable.",
        ]
    if profile == "family":
        return [
            "A few meaningful moments made today special.",
            "Grateful for the moments that matter.",
            "Some memories are best enjoyed in the moment.",
        ]
    if profile == "contact":
        return [
            "Always glad to stay connected.",
            "Good conversations are worth appreciating.",
            "I value thoughtful connections.",
        ]
    return [
        "A positive moment worth appreciating.",
        "Glad to have enjoyed a little variety today.",
        "A simple moment made the day better.",
    ]


@lru_cache(maxsize=8)
def _neutral_variant_bank(profile: str) -> tuple[str, ...]:
    """Build profile-level neutral variants once; per-post work stays small."""
    adjectives = ("focused", "balanced", "productive", "satisfying", "thoughtful", "positive", "steady", "refreshing", "rewarding", "calm", "meaningful", "purposeful")
    progress_phrases = ("good momentum", "meaningful progress", "a fresh perspective", "room to recharge", "a sense of balance", "time for what matters", "a welcome reset", "a little breathing room", "steady progress", "a positive outlook")
    actions = ("made meaningful progress", "moved a few priorities forward", "found time to reset", "kept a balanced pace", "made room for what matters", "made the most of the moment", "focused on what matters", "found a little breathing room")
    variants: list[str] = []
    if profile == "mobile_work":
        variants.extend(f"A {adjective} day with {phrase}." for adjective in adjectives for phrase in progress_phrases)
        variants.extend(f"Glad to have {action}." for action in actions)
    elif profile == "location":
        changes = ("change of pace", "fresh perspective", "different point of view", "chance to slow down", "new experience", "moment to reset", "welcome pause", "simple pleasure")
        variants.extend(f"A {adjective} {change}." for adjective in ("refreshing", "welcome", "pleasant", "much-needed", "simple", "memorable", "lovely", "unexpected") for change in changes)
        variants.extend(f"Enjoyed {noun} and made the most of the moment." for noun in ("a little variety", "a fresh perspective", "some quiet time", "a welcome pause", "a change of pace", "a simple experience"))
    elif profile == "routine":
        rhythms = ("a comfortable pace", "a healthier balance", "a flexible rhythm", "the things that matter", "small steps", "a little breathing room", "time to recharge", "a steady approach")
        variants.extend(f"A {adjective} approach to {rhythm}." for adjective in adjectives for rhythm in rhythms)
        variants.extend(f"Taking things one step at a time, with {phrase}." for phrase in progress_phrases)
    elif profile == "family":
        moments = ("moments worth keeping", "reasons to smile", "little things to appreciate", "memories to treasure", "time to be present", "good moments along the way", "a grateful heart", "the present moment")
        variants.extend(f"A {adjective} day with {moment}." for adjective in adjectives for moment in moments)
        variants.extend(f"Grateful for {moment}." for moment in moments)
    elif profile == "contact":
        variants.extend(f"{prefix} {ending}." for prefix in ("I value", "Always appreciate", "Glad for", "Making room for") for ending in ("good conversations", "thoughtful connections", "meaningful moments", "the people who matter"))
    else:
        variants.extend(f"A {adjective} day with {phrase}." for adjective in adjectives for phrase in progress_phrases)
        variants.extend(f"Glad to have {action}." for action in actions)
    # Keep the context-matched candidate at index zero. Rotating the candidate
    # list by post position would demote the most relevant rewrite unpredictably.
    combined = list(dict.fromkeys(
        list(SAFE_REWRITE_BANK.get(profile, SAFE_REWRITE_BANK["general"]))
        + variants + list(SAFE_REWRITE_BANK["general"])
    ))
    return tuple(combined)


def _candidate_rewrites(profile: str, source_text: str) -> list[str]:
    """Context-matched first choices followed by a cached neutral alternative bank."""
    return list(dict.fromkeys(_contextual_rewrites(source_text, profile) + list(_neutral_variant_bank(profile))))


def _person_preserving_rewrites(source_text: str, features: list[dict[str, Any]], profile: str) -> list[str]:
    """Preserve harmless human names while generalizing sensitive place details.

    This applies only when the finding is location/area related and the person's
    name is not itself a redaction target. It intentionally avoids asserting an
    unverified relationship between names.
    """
    if profile != "location":
        return []
    names = list(dict.fromkeys(
        str(name).strip() for feature in features for name in feature.get("people", [])
        if str(name).strip() and re.search(rf"(?<!\w){re.escape(str(name))}(?!\w)", source_text, re.I)
    ))
    if not names:
        return []
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    text = source_text.casefold()
    if re.search(r"\b(?:met|joined|caught\s+up|spent\s+time|discussed|conversation|catch[- ]?up)\b", text):
        if len(names) == 1:
            return [
                f"I enjoyed a relaxed catch-up with {joined}.",
                f"It was lovely having a good conversation with {joined}.",
                f"I appreciated spending some time with {joined}.",
            ]
        return [
            f"I enjoyed a relaxed catch-up with {joined}.",
            f"{joined} joined me for a good conversation.",
            f"It was lovely spending some time with {joined}.",
        ]
    if re.search(r"\b(?:called|sent|texted|messaged|emailed|spoke)\b", text):
        if len(names) == 1:
            return [
                f"I heard from {joined} and appreciated the update.",
                f"I had a pleasant conversation with {joined}.",
                f"It was good to reconnect with {joined}.",
            ]
        return [
            f"I heard from {joined} and appreciated the update.",
            f"I had a pleasant conversation with {joined}.",
            f"It was good to reconnect with {joined}.",
        ]
    return [
        f"I appreciated hearing from {joined}.",
        f"A good conversation made the day brighter with {joined}.",
        f"A thoughtful exchange with {joined} was appreciated.",
    ]


def _scan_residuals(text: str, targets: list[dict[str, str]], features: list[dict[str, Any]], profile: str) -> list[str]:
    residuals: set[str] = set()
    for target in targets:
        if re.search(re.escape(target["value"]), text, re.I):
            residuals.add(target["type"])
    if DAY_SEQUENCE_RE.search(text) or WEEKDAY_PATTERN_RE.search(text):
        residuals.add("weekday")
    if TIME_RE.search(text):
        residuals.add("time")
    if DATE_RE.search(text):
        residuals.add("date")
    if EMAIL_PATTERN_RE.search(text):
        residuals.add("email")
    if PHONE_PATTERN_RE.search(text):
        residuals.add("phone")
    # These are risk-family checks: neutral wording must not retain the cues
    # responsible for the cross-post inference.
    if profile == "mobile_work" and re.search(
        r"\b(?:client|contract|proposal|figures|metrics|feedback|revisions?|version|copy|draft|section|wording|totals?|entries|calculations?|report|requirements?|alignment|hotel|lounge|library|cafe|café|coworking|office\s+desk|"
        r"atrium|reading\s+room|terrace|waterfront|warehouse|station|supplier|terms|sign[- ]?off|deliverables?|"
        r"inspection|forecast|measurements?|floor\s+plan|material\s+specification|drawing|model|approval|discrepanc(?:y|ies))\b",
        text, re.I,
    ):
        residuals.add("work_or_venue_context")
    if profile == "location" and re.search(
        r"\b(?:cafe|café|coffee\s+shop|coffee\s+place|bakery|library|reading\s+room|hotel|lounge|station|platform|bus\s+stop|"
        r"park|pharmacy|clock\s+tower|water\s+tower|cinema|old\s+bridge|stone\s+bridge|green\s+building|crossing|delivery\s+entrance|train\s+noise|upstairs\s+room|river\s+path|behind|opposite|between|counter|"
        r"corner|entrance|nearby\s+area|usual\s+spot|same\s+place|regular\s+stop)\b",
        text, re.I,
    ):
        residuals.add("venue_or_landmark_context")
    if profile == "routine" and re.search(
        r"\b(?:every|each|daily|weekly|weekday|weekend|usual|regularly|same\s+(?:time|route|bus|schedule|driver|announcement)|"
        r"before\s+sunrise|early\s+start|morning\s+routine|regular\s+stop|predictable\s+route|"
        r"same\s+arrangements|little\s+one|school\s+run|pickup|drop[- ]?off|first\s+connection|familiar\s+start|"
        r"morning\s+journey|same\s+announcement|usual\s+route|old\s+connection|new\s+connection|quiet\s+when\s+i\s+return|"
        r"house\s+(?:is\s+)?(?:usually\s+)?quiet|house\s+stays\s+empty)\b",
        text, re.I,
    ):
        residuals.add("recurrence_context")
    if profile == "coordination" and re.search(
        r"\b(?:appointment|pickup|collect|collection|before\s+dinner|afterward|usual\s+person|another\s+person|folder|afternoon\s+arrangement|helper|handoff)\b",
        text, re.I,
    ):
        residuals.add("coordination_context")
    if profile == "family" and re.search(
        r"\b(?:my\s+(?:daughter|son|child|kid|children|wife|husband|partner|sister|brother|mother|father)|school\s+pickup|daycare|nursery|grandma|grandmother|grandpa|grandfather|caregiver)\b",
        text, re.I,
    ):
        residuals.add("family_relationship_context")
    return sorted(residuals)


WEEKDAY_PATTERN_RE = re.compile(r"\b(?:Monday|Mon|Tuesday|Tue|Tues|Wednesday|Wed|Thursday|Thu|Thur|Thurs|Friday|Fri|Saturday|Sat|Sunday|Sun)\b", re.I)
EMAIL_PATTERN_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_PATTERN_RE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}(?!\w)")


def build_recommendations(posts: list[dict[str, Any]], features: list[dict[str, Any]], findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build distinct, privacy-minimal rewrites for every affected draft.

    Suggestions are neutral replacements, not generic warnings. They deliberately
    remove the entities and cross-post cues supporting the detected finding. The
    residual scan proves only that known, detected cues are absent; it is not a
    guarantee of zero real-world privacy risk.
    """
    finding_by_post: dict[str, list[dict[str, Any]]] = {}
    for finding in findings:
        for post_id in finding.get("supporting_post_ids", []):
            finding_by_post.setdefault(str(post_id), []).append(finding)
    feature_by_post: dict[str, list[dict[str, Any]]] = {}
    for feature in features:
        feature_by_post.setdefault(str(feature["post_id"]), []).append(feature)

    recommendations: list[dict[str, Any]] = []
    # Primary and alternative rewrites are unique across the sequence, not just
    # within one card, so a batch of drafts never receives cloned suggestions.
    used_suggestions: set[str] = set()
    for post_index, post in enumerate(posts):
        post_id = str(post["id"])
        related_findings = finding_by_post.get(post_id, [])
        if not related_findings:
            continue
        related_features = feature_by_post.get(post_id, [])
        profile = _profile_for(related_findings, related_features)
        targets = _typed_targets(related_features, related_findings)
        # Keep sequence-wide variation for ordinary-sized reports. Once the
        # candidate bank is exhausted, reuse is allowed across different cards,
        # but the three options within each card must remain distinct.
        if len(used_suggestions) > 256:
            used_suggestions.clear()
        source_text = str(post.get("text", ""))
        person_preserving = _person_preserving_rewrites(source_text, related_features, profile)
        candidate_pool = list(dict.fromkeys(
            person_preserving + _contextual_rewrites(source_text, profile) + list(_neutral_variant_bank(profile))
        ))
        safe_candidates: list[str] = []
        for candidate in candidate_pool:
            if candidate in used_suggestions:
                continue
            if not _scan_residuals(candidate, targets, related_features, profile):
                safe_candidates.append(candidate)
                if len(safe_candidates) == 3:
                    break
        # If sequence-level uniqueness is exhausted, fall back to per-card
        # uniqueness. Never sacrifice the residual scan to fill the card.
        if len(safe_candidates) < 3:
            for candidate in candidate_pool:
                if candidate in safe_candidates:
                    continue
                if not _scan_residuals(candidate, targets, related_features, profile):
                    safe_candidates.append(candidate)
                    if len(safe_candidates) == 3:
                        break
        if not safe_candidates:
            safe_candidates = ["A moment worth remembering."]
        primary = safe_candidates[0]
        alternatives = safe_candidates[1:3]
        used_suggestions.update([primary, *alternatives])

        residuals = _scan_residuals(primary, targets, related_features, profile)
        subjects = sorted({
            "author" if feature.get("subject") == "author_historical" else str(feature.get("subject", "unknown"))
            for feature in related_features
        })
        affected = "mixed" if len(subjects) > 1 else (subjects[0] if subjects else "unknown")
        target_types = list(dict.fromkeys(item["type"] for item in targets))
        recommendations.append({
            "post_id": post_id,
            "original_text": str(post.get("text", "")),
            "suggested_rewrite": primary,
            "status": "suggestion_generated" if not residuals else "manual_review_required",
            "rewrite_mode": "privacy_minimal",
            "rewrite_quality": "context_matched_neutral_replacement",
            "rewrite_profile": profile,
            "reason": "A context-matched replacement is provided; detected identifiers and sequence cues are screened before it is returned.",
            "alternatives": alternatives,
            "media_actions": ["Review visible faces, school or workplace logos, signs, house numbers, screens and reflections in attached media."]
                if any(post.get(name) for name in ("media_text", "image_text", "image_description")) else [],
            "affected_subject": affected,
            "source_post_id": post.get("source_post_id") or None,
            "redaction_targets": targets,
            "entity_types_detected": target_types,
            "residual_sensitive_patterns": residuals,
            "detected_residual_count": len(residuals),
            "post_rewrite_screening": {
                "status": "zero_detected_residuals" if not residuals else "manual_review_required",
                "score": 0 if not residuals else None,
                "scope": "No cue identified by this analysis remains in this replacement; this is not a guarantee against unknown or external information.",
            },
        })
    return recommendations
