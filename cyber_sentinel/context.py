"""Clause-level context and subject attribution for privacy analysis."""
from __future__ import annotations

import hashlib
import re
from typing import Any

RELATION = ("friend|best friend|roommate|housemate|neighbor|neighbour|coworker|co-worker|colleague|"
            "sister|brother|mother|mom|mum|father|dad|parent|partner|husband|wife|spouse|"
            "son|daughter|child|kid|nephew|niece|cousin|grandmother|grandfather|grandparent|aunt|uncle|little\\s+one|little\\s+ones")
RELATION_RE = re.compile(rf"\bmy\s+(?:{RELATION})\b", re.I)
FAMILY_RELATION = (r"sister|brother|mother|mom|mum|father|dad|parent|partner|husband|wife|spouse|"
                   r"son|daughter|child|kid|nephew|niece|cousin|grandmother|grandfather|grandparent|aunt|uncle|little\s+one|little\s+ones")
FAMILY_RELATION_RE = re.compile(rf"\bmy\s+(?:{FAMILY_RELATION})\b", re.I)
NAMED_RELATION_RE = re.compile(
    rf"(?i:\bmy\s+(?P<relation>(?:{RELATION}))\s+)(?P<name>(?-i:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?))\b"
)
FIRST_PERSON_RE = re.compile(r"\b(?:i|i'm|i’ve|i've|me|mine|we|our|ours|us)\b", re.I)
COLLECTIVE_RE = re.compile(r"\b(?:we|our|ours|us|together)\b", re.I)
THIRD_PERSON_SUBJECT_RE = re.compile(
    r"^\s*(?:he|she|her\s+family|they|the\s+same\s+person|the\s+usual\s+person|the\s+little\s+ones?|someone|the\s+child|the\s+kids?|grandma|grandmother|"
    r"grandpa|grandfather|the\s+person\s+who|the\s+person\s+with|the\s+one\s+who|someone\s+else|my\s+(?:daughter|son|child|kid|husband|wife|partner|friend|sister|brother|mother|father|cousin|colleague|coworker|co-worker|roommate|neighbor|neighbour))\b",
    re.I,
)
NAMED_PERSON_ACTION_SUBJECT_RE = re.compile(
    r"^\s*(?P<name>[A-Z][a-z]{2,})\s+"
    r"(?:said|texted|called|met|helped|joined|works|lives|likes|loves|enjoys|attends|needs|sent|emailed|messaged|"
    r"asked|wrote|shared|joined|visited|collected|picked\s+up|told|reviewed|approved)\b"
)
NAMED_PERSON_STATE_SUBJECT_RE = re.compile(
    r"^\s*(?P<name>[A-Z][a-z]{2,})\s+(?:has|gets|goes|leaves|starts|collects|finishes|arrives|takes|is|was|will)\b"
)
ORGANIZATION_ACTION_SUBJECT_RE = re.compile(
    r"^\s*(?P<name>[A-Z][A-Za-z0-9&.'’-]{2,})\s+(?:sent\s+(?:the|a|our|its)\s+(?:(?:revised|updated|final|new|attached|requested)\s+)?(?:documents?|files?|contract|proposal|terms|statement|report|invoice)|"
    r"issued|announced|published|provided\s+(?:the|a|its))\b"
)

COMMON_GIVEN_NAMES = {
    "alex", "amelia", "amy", "andrew", "anna", "avery", "ben", "benjamin", "casey", "charlie",
    "chloe", "daniel", "david", "ella", "emily", "emma", "ethan", "grace", "hannah", "harry",
    "isabella", "jack", "james", "jane", "jordan", "joseph", "joshua", "lily", "liam", "lucas",
    "madison", "maya", "mia", "michael", "morgan", "noah", "oliver", "olivia", "robin", "riley",
    "ryan", "sam", "sarah", "sophia", "taylor", "thomas", "william", "zoe",
}
WEEKDAY_WORDS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
GENERIC_CAPITALIZED_SUBJECTS = {
    "apparently", "meeting", "someone", "anyone", "everyone", "nobody", "the", "this", "that", "tomorrow", "yesterday"
}

def _has_named_person_subject(clause: str) -> bool:
    if ORGANIZATION_ACTION_SUBJECT_RE.search(clause):
        return False
    action = NAMED_PERSON_ACTION_SUBJECT_RE.search(clause)
    if action:
        name = action.group("name").casefold()
        return name not in WEEKDAY_WORDS | GENERIC_CAPITALIZED_SUBJECTS
    state = NAMED_PERSON_STATE_SUBJECT_RE.search(clause)
    if state:
        name = state.group("name").casefold()
        return name in COMMON_GIVEN_NAMES
    return False

FICTION_RE = re.compile(r"\b(?:in\s+my\s+(?:novel|story|screenplay|script|fiction)|from\s+my\s+(?:novel|story|screenplay|script)|(?:writing|drafting)\s+(?:a\s+)?(?:novel|story|scene|screenplay|script)|fictional\s+character|my\s+(?:D&D|DND|role[- ]playing)\s+character|in\s+this\s+(?:novel|story|scene)|this\s+is\s+a\s+scene\s+from\s+my\s+(?:novel|story))\b", re.I)
SEQUENCE_NARRATIVE_RE = re.compile(r"\b(?:detective|fictional\s+daughter|character|protagonist|plot|scene|his\s+house|her\s+house|his\s+routine|her\s+routine)\b", re.I)
HYPOTHETICAL_RE = re.compile(r"\b(?:imagine(?:\s+if)?|suppose(?:\s+that)?|hypothetically|for\s+example|a\s+person\s+who|someone\s+who|if\s+(?:you|someone|a\s+person|one)\s+were|let's\s+say|consider\s+someone)\b", re.I)
STRONG_HYPOTHETICAL_RE = re.compile(r"\b(?:imagine(?:\s+if)?|suppose(?:\s+that)?|hypothetically|let's\s+say|if\s+i\s+(?:were|was|lived|worked|went|visited|stayed))\b", re.I)
HISTORICAL_RE = re.compile(r"\b(?:i\s+once\s+(?:spent|lived|worked|went|visited|took)|used\s+to\s+live|no\s+longer\s+live|moved\s+away\s+from|formerly\s+lived|previously\s+lived|my\s+old\s+address|former\s+home|back\s+when\s+i\s+lived|when\s+i\s+lived|used\s+to\s+work|those\s+days\s+ended)\b", re.I)
SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?;])\s+")
ABBREVIATION_END_RE = re.compile(r"\b(?:St|Rd|Dr|Ave|Blvd|Ln|Ct)\.$", re.I)
SENTENCE_STARTER_RE = re.compile(
    r"^(?:I|I'm|I've|We|We're|We've|My|He|She|They|It|Now|Currently|Today|Yesterday|Then|However|But|Back|Leaving|Working|First|This|That)\b",
    re.I,
)
QUOTE_RE = re.compile(r'“([^”]{1,3000})”|"([^"]{1,3000})"|‘([^’]{1,3000})’')
QUOTE_ATTRIBUTION_RE = re.compile(rf"\b(?:my\s+(?:{RELATION})|he|she|they|a\s+friend)\s+(?:texted|messaged|wrote|said|told\s+me|posted|sent\s+me)\b", re.I)


def _is_negated(text: str, start: int) -> bool:
    prefix = text[max(0, start - 35):start]
    return bool(re.search(r"\b(?:not|never|isn't|isnt|wasn't|wasnt|aren't|arent|don't|doesn't|didn't|can't|cannot)\s+(?:currently\s+)?$", prefix, re.I))


def _has_positive(pattern: re.Pattern[str], text: str) -> bool:
    return any(not _is_negated(text, match.start()) for match in pattern.finditer(text))


def _split_sentences(text: str) -> list[str]:
    """Split sentence punctuation while protecting initials and common abbreviations."""
    protected: dict[str, str] = {}

    def protect(match: re.Match[str]) -> str:
        token = f"ZZABBREVIATION{len(protected)}ZZ"
        protected[token] = match.group(0)
        return token

    # Dotted initialisms such as C.P. must remain intact for venue-alias extraction.
    working = re.sub(r"(?<![A-Za-z])(?:[A-Za-z]\.){2,4}", protect, text)
    pieces = SENTENCE_BOUNDARY_RE.split(working)
    if protected:
        pieces = [piece for piece in pieces for token, original in protected.items() for piece in [piece.replace(token, original)]]
    sentences: list[str] = []
    for piece in pieces:
        if not piece:
            continue
        if sentences and ABBREVIATION_END_RE.search(sentences[-1].rstrip()) and not SENTENCE_STARTER_RE.match(piece.lstrip()):
            sentences[-1] = f"{sentences[-1]} {piece}"
        else:
            sentences.append(piece)
    return sentences or [text]


def _split_clauses(text: str) -> list[str]:
    raw: list[str] = []
    for sentence in _split_sentences(text):
        raw.extend(re.split(r"\s+[—–]\s+|,\s+(?=(?:but|however|whereas)\b)", sentence))
    clauses: list[str] = []
    for item in raw:
        # A separate first-person predicate deserves its own attribution record.
        parts = re.split(r"\s+but\s+(?=(?:now\s+)?i\b)|\s+and\s+(?=i\s+(?:am|work|live|go|leave|visit|pick|take|study|run|commute))", item, flags=re.I)
        clauses.extend(part.strip(" ,") for part in parts if part.strip(" ,"))
    return clauses or [text]


def _subject_reference(clause: str, subject: str) -> str:
    """Return a conservative per-person grouping key for cross-post analysis.

    Unnamed third parties are kept post-local to avoid merging unrelated people.
    Explicit named people or explicit relationship roles can be grouped as a
    tentative role-level reference, not as a verified identity.
    """
    if subject in {"author", "author_historical", "mixed", "collective"}:
        return "author"
    if subject != "third_party":
        return f"{subject}:{hashlib.sha256(clause.casefold().encode('utf-8')).hexdigest()[:12]}"
    named = NAMED_RELATION_RE.search(clause)
    if named:
        return "third_party:name:" + re.sub(r"[^a-z0-9]+", "_", named.group("name").casefold()).strip("_")
    # An explicit singular discourse role can be linked to later pronouns only
    # when the sequence contains exactly one such antecedent (handled below).
    if re.search(r"\bthe\s+same\s+person\b", clause, re.I):
        return "third_party:role:singular_person"
    relation = re.search(rf"\bmy\s+(?P<role>{RELATION})\b", clause, re.I)
    if relation:
        role = re.sub(r"\s+", "_", relation.group("role").casefold())
        return "third_party:role:" + role
    action_name = NAMED_PERSON_ACTION_SUBJECT_RE.search(clause)
    if action_name:
        return "third_party:name:" + action_name.group("name").casefold()
    return "third_party:post_local:" + re.sub(r"[^a-z0-9]+", "_", clause.casefold()).strip("_")[:48]


def _classify_clause(clause: str) -> dict[str, Any]:
    first_person_match = FIRST_PERSON_RE.search(clause)
    strong_hypothetical_matches = [
        match for match in STRONG_HYPOTHETICAL_RE.finditer(clause)
        if not _is_negated(clause, match.start())
    ]
    strong_hypothetical_precedes_personal = bool(strong_hypothetical_matches) and (
        first_person_match is None
        or strong_hypothetical_matches[0].start() < first_person_match.start()
    )

    if _has_positive(FICTION_RE, clause):
        subject, confidence, reason = "fictional", "high", "This clause explicitly describes a fictional or narrative context."
    elif strong_hypothetical_precedes_personal:
        subject, confidence, reason = "hypothetical", "high", "This clause explicitly introduces a hypothetical or conditional scenario."
    elif _has_positive(HYPOTHETICAL_RE, clause) and first_person_match is None:
        subject, confidence, reason = "hypothetical", "high", "This clause explicitly describes a hypothetical or illustrative scenario."
    else:
        relation = bool(RELATION_RE.search(clause))
        personal = bool(FIRST_PERSON_RE.search(clause) and not re.match(r"^\s*my\s+", clause, re.I))
        named_person_subject = _has_named_person_subject(clause)
        third_person_subject = bool(THIRD_PERSON_SUBJECT_RE.search(clause) or named_person_subject)
        if named_person_subject and personal:
            subject, confidence, reason = "mixed", "medium", "The clause mentions another named person while also describing the account owner's action or involvement."
        elif named_person_subject or third_person_subject:
            subject, confidence, reason = "third_party", "high", "The clause appears to describe another person or dependent rather than the account owner."
        elif COLLECTIVE_RE.search(clause):
            subject, confidence, reason = "collective", "medium", "The clause describes a shared or group activity; the affected subject may include the author and others."
        elif relation and personal:
            subject, confidence, reason = "mixed", "medium", "The clause combines first-person information with a family or another person's context. Both may be affected."
        elif _has_positive(HISTORICAL_RE, clause) and not re.search(r"\b(?:now|currently|today)\b", clause, re.I):
            subject, confidence, reason = "author_historical", "medium", "This clause appears to describe a former situation and is not treated as a current home or work anchor."
        else:
            subject, confidence, reason = "author", "medium", "No explicit non-author, fictional or hypothetical subject was identified; the clause is conservatively treated as author-attributed."
    return {
        "text": clause, "subject": subject, "subject_confidence": confidence, "subject_reason": reason,
        "historical": subject == "author_historical", "fictional": subject == "fictional",
        "hypothetical": subject == "hypothetical",
        "child_cue": bool(re.search(r"\b(?:my\s+)?(?:daughter|son|child|kid|children|school pickup|daycare)\b", clause, re.I)),
        "relationship_cue": bool(RELATION_RE.search(clause)),
        "family_relationship_cue": bool(FAMILY_RELATION_RE.search(clause) or re.search(r"\b(?:daughter|son|child|kid|children|grandma|grandmother|grandpa|grandfather)\b", clause, re.I)),
        "subject_ref": _subject_reference(clause, subject),
    }


def classify_post(post: dict[str, Any]) -> dict[str, Any]:
    fields = [post.get("text", ""), post.get("media_text", ""), post.get("image_text", ""), post.get("image_description", "")]
    full_text = "\n".join(str(value) for value in fields if value).strip()
    if not full_text and post.get("place_hint"):
        full_text = str(post["place_hint"]).strip()
    quote_matches = list(QUOTE_RE.finditer(full_text))
    attribution_match = QUOTE_ATTRIBUTION_RE.search(full_text[:quote_matches[0].start()]) if quote_matches else None
    quote_attributed = bool(attribution_match)
    quote_segments = [next(group for group in match.groups() if group is not None) for match in quote_matches]
    if quote_matches:
        kept: list[str] = []
        cursor = 0
        for match in quote_matches:
            kept.append(full_text[cursor:match.start()])
            cursor = match.end()
        kept.append(full_text[cursor:])
        if quote_attributed and attribution_match:
            prefix = full_text[:quote_matches[0].start()]
            prefix = prefix[:attribution_match.start()] + prefix[attribution_match.end():]
            kept[0] = prefix
        base_text = " ".join(kept)
    else:
        base_text = full_text

    segments = [_classify_clause(clause) for clause in _split_clauses(base_text) if clause.strip()]
    for quote in quote_segments:
        segments.append({
            "text": quote, "subject": "third_party" if quote_attributed else "unknown",
            "subject_confidence": "medium" if quote_attributed else "low",
            "subject_reason": "Quoted text is reviewed separately and is not automatically attributed to the account owner.",
            "historical": False, "fictional": False, "hypothetical": False,
            "child_cue": bool(re.search(r"\b(?:daughter|son|child|kid|children|school|daycare)\b", quote, re.I)),
            "relationship_cue": bool(RELATION_RE.search(quote)),
            "family_relationship_cue": bool(FAMILY_RELATION_RE.search(quote)),
            "subject_ref": _subject_reference(quote, "third_party" if quote_attributed else "unknown"), "quoted": True,
        })
    if not segments and full_text:
        segments.append({"text": full_text, "subject": "unknown", "subject_confidence": "low", "subject_reason": "No reliable attribution was possible.", "historical": False, "fictional": False, "hypothetical": False, "child_cue": False, "relationship_cue": False})
    return {"post_id": str(post["id"]), "full_text": full_text, "segments": segments,
            "has_unattributed_quote": bool(quote_matches and not quote_attributed), "quoted_segment_count": len(quote_matches)}


def classify_sequence(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Classify clauses and carry explicit named relationships across the supplied sequence.

    A name introduced as "my daughter Emily" is not later mistaken for a venue
    when another draft says "Emily has a school event". The link is limited to
    an explicit relationship-name pair in the current review sequence.
    """
    contexts = [classify_post(post) for post in posts]
    # Sequence-level fiction propagation is intentionally narrow: an explicit
    # fiction declaration can contextualize earlier third-person narrative
    # fragments only when the sequence contains repeated narrative cues and no
    # first-person personal-disclosure clause. It never suppresses a mixed
    # sequence that also contains direct first-person disclosures.
    all_segments = [segment for context in contexts for segment in context["segments"]]
    explicit_fiction = any(_has_positive(FICTION_RE, context["full_text"]) for context in contexts)
    narrative_segments = [segment for segment in all_segments if SEQUENCE_NARRATIVE_RE.search(segment["text"])]
    personal_segments = [segment for segment in all_segments if FIRST_PERSON_RE.search(segment["text"])
                         and not _has_positive(FICTION_RE, segment["text"])]
    if explicit_fiction and len(narrative_segments) >= 2 and not personal_segments:
        for segment in all_segments:
            segment["subject"] = "fictional"
            segment["subject_confidence"] = "high"
            segment["subject_reason"] = (
                "An explicit fiction declaration and repeated third-person narrative cues elsewhere in this sequence indicate a shared fictional scenario."
            )
            segment["fictional"] = True
            segment["hypothetical"] = False
            segment["historical"] = False
    known_people: dict[str, dict[str, Any]] = {}
    for context in contexts:
        for segment in context["segments"]:
            for match in NAMED_RELATION_RE.finditer(segment["text"]):
                name = " ".join(match.group("name").casefold().split())
                relation = match.group("relation").casefold()
                known_people[name] = {
                    "name": match.group("name"),
                    "child": relation in {"son", "daughter", "child", "kid", "children"},
                    "relationship": True,
                }
            # Sentence-initial common given names followed by person-like
            # predicates ("Sarah has...", "Emily starts...") are typed as
            # people. Ambiguous capitalized tokens without this grammatical cue
            # are not force-classified.
            for pattern in (NAMED_PERSON_ACTION_SUBJECT_RE, NAMED_PERSON_STATE_SUBJECT_RE):
                for match in pattern.finditer(segment["text"]):
                    person_name = match.group("name")
                    if _has_named_person_subject(segment["text"]):
                        known_people.setdefault(person_name.casefold(), {"name": person_name, "child": False, "relationship": False})
    # Conservative singular-role coreference: "the same person" followed by
    # "she/he/her" may describe one third party, but only when the sequence has
    # exactly one anonymous singular-person antecedent and no competing named
    # or role antecedent. This never merges multiple people on a shared account.
    singular_role_count = sum(
        bool(re.search(r"\bthe\s+same\s+person\b", segment["text"], re.I))
        for segment in all_segments
    )
    competing_role_count = sum(
        bool(re.search(r"\b(?:another\s+person|someone\s+else|the\s+manager|the\s+colleague|the\s+owner)\b", segment["text"], re.I))
        for segment in all_segments
    )
    if singular_role_count == 1 and competing_role_count == 0:
        for segment in all_segments:
            if re.match(r"^\s*(?:she|he|her\s+family)\b", segment["text"], re.I) or re.search(
                r"\bwhen\s+(?:she|he)\s+arrives\b", segment["text"], re.I
            ):
                if segment.get("subject") not in {"fictional", "hypothetical"}:
                    segment["subject"] = "third_party"
                    segment["subject_ref"] = "third_party:role:singular_person"
                    segment["subject_confidence"] = "tentative"
                    segment["subject_reason"] = "A pronoun may refer to the single explicitly introduced third-party role in this sequence; identity is not verified."

    for context in contexts:
        context["identified_person_names"] = [item["name"] for item in known_people.values()]
        for segment in context["segments"]:
            matched_people = [
                person for key, person in known_people.items()
                if re.search(rf"(?<!\w){re.escape(key)}(?!\w)", segment["text"], re.I)
            ]
            if not matched_people or segment["subject"] in {"fictional", "hypothetical"}:
                continue
            has_first_person = bool(FIRST_PERSON_RE.search(segment["text"]))
            if not has_first_person and segment["subject"] == "third_party":
                # Reuse a person name already introduced by an explicit relation
                # (for example, "my daughter Emily" followed by "Emily has...").
                segment["subject_ref"] = "third_party:name:" + str(matched_people[0]["name"]).casefold()
            if segment["subject"] in {"author", "author_historical", "unknown"}:
                segment["subject"] = "mixed" if has_first_person else "third_party"
                segment["subject_ref"] = "author+third_party" if has_first_person else _subject_reference(segment["text"], "third_party")
                segment["subject_confidence"] = "medium"
                segment["subject_reason"] = (
                    "A person named in this clause was explicitly identified through a relationship disclosure elsewhere in the supplied sequence."
                )
            elif has_first_person and segment["subject"] == "third_party":
                segment["subject"] = "mixed"
                segment["subject_ref"] = "author+third_party"
                segment["subject_confidence"] = "medium"
                segment["subject_reason"] = "The clause combines the author's activity with a person identified elsewhere in the sequence."
            segment["relationship_cue"] = bool(segment.get("relationship_cue")) or any(person.get("relationship", False) for person in matched_people)
            segment["child_cue"] = bool(segment.get("child_cue")) or any(person["child"] for person in matched_people)
    return contexts
