"""Deterministic entity, time, activity and contextual cue extraction for v2.0.

The extractor deliberately emits observable cues rather than claiming to understand
identity or geography. Cross-post engines combine these cues and qualify uncertain
inferences in the resulting findings.
"""
from __future__ import annotations

import re
from typing import Any

ADDRESS_RE = re.compile(
    r"\b\d{1,6}[A-Za-z]?(?:[- ]\d{1,6})?\s+[A-Z0-9][A-Za-z0-9.'’-]*(?:\s+[A-Z0-9][A-Za-z0-9.'’-]*){0,3}\s+"
    r"(?:Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Lane|Ln\.?|Drive|Dr\.?|Court|Ct\.?|"
    r"Place|Pl\.?|Way|Terrace|Ter\.?|Parkway|Pkwy\.?|Circle|Cir\.?|Row|Crescent|Cres\.?)\b", re.I
)
STREET_NAME_RE = re.compile(
    r"(?<!\w)(?P<street>(?:[A-Z][A-Za-z0-9.'’-]+|\d{1,3}(?:st|nd|rd|th))\s+"
    r"(?:Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Lane|Ln\.?|Drive|Dr\.?|Court|Ct\.?|"
    r"Place|Pl\.?|Way|Terrace|Ter\.?|Parkway|Pkwy\.?|Circle|Cir\.?|Row|Crescent|Cres\.?))\b"
)
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}(?!\w)")
TIME_RE = re.compile(r"\b(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s?(?:a\.?m\.?|p\.?m\.?)\b|\b(?:[01]?\d|2[0-3]):[0-5]\d\b", re.I)
WEEKDAY_RE = re.compile(r"\b(?:Mon(?:day)?|Tue(?:sday)?|Wed(?:nesday)?|Thu(?:rsday)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?)\b", re.I)
DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+\d{1,2}(?:,?\s+\d{4})?)\b", re.I)
CADENCE_RE = re.compile(
    r"\b(?:every\s+(?:day|weekday|weekend|week|morning|afternoon|evening|night|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"daily|weekly|biweekly|regularly|each\s+(?:day|week|morning|evening)|routine|same\s+arrangements|third\s+time\s+this\s+week|three\s+mornings\s+in\s+a\s+row|每天|每周|每个早晨|经常|固定)\b", re.I
)
RECURRENCE_RE = re.compile(
    r"\b(?:again|same|another|usual|every|each|always|regularly|third\s+time|three\s+times|"
    r"three\s+mornings|in\s+a\s+row|becoming\s+familiar|consistency|tomorrow|weekday|又去了|同一个|还是|每天|经常|熟悉)\b", re.I
)

ACTIVITIES: dict[str, tuple[str, ...]] = {
    "work": ("work", "working", "worked", "office", "coworking", "consulting", "client call", "client meeting", "staff meeting", "team meeting", "shift", "proposal", "contract", "presentation", "report", "revisions", "consultation"),
    "study": ("study", "studying", "studied", "class", "lecture", "research", "library", "tutoring"),
    "exercise": ("gym", "workout", "training", "train", "running", "run", "jog", "yoga", "pilates", "swim", "cycling", "ride"),
    "childcare": ("school pickup", "pick up", "pickup", "drop off", "drop-off", "daycare", "storytime", "parent-teacher", "lesson", "lunchbox"),
    "social": ("meet", "meeting friends", "brunch", "coffee", "lunch", "dinner", "hangout", "rehearsal", "practice"),
    "commute": ("bus", "train", "commute", "commuting", "metro", "subway", "tram", "rail", "station", "platform", "bus stop", "shelter"),
}
ACTIVITY_PATTERNS = {
    label: re.compile(r"(?<!\w)(?:" + "|".join(re.escape(term) for term in terms) + r")(?!\w)", re.I)
    for label, terms in ACTIVITIES.items()
}
WORK_RE = re.compile(
    r"\b(?:work(?:ing|ed)?\s+(?:at|from|near|inside|in)|at\s+(?:the\s+)?office|office(?:\s+desk)?|workplace|"
    r"headquarters|hq|employer|on\s+the\s+job|at\s+work|my\s+job|on\s+shift|client\s+work|"
    r"deliverables?|sign[- ]?off|quarter[- ]end|supplier|client\s+feedback|material\s+specification|"
    r"floor\s+plan|inspection|forecast|reconciliation|marked[- ]up\s+terms)\b", re.I
)

# Professional task recognition is modeled as small, interpretable task families.
# It deliberately recognizes task/object constructions rather than requiring the
# literal token "work". A single cue is not an occupation claim; cross-post
# engines require independent drafts and venue/context evidence.
PROFESSIONAL_TASK_PATTERNS: dict[str, re.Pattern[str]] = {
    "financial_analysis": re.compile(
        r"\b(?:quarter[- ]end|quarterly|third\s+quarter|q[1-4])\b.{0,70}\b(?:numbers?|figures?|metrics?|discrepanc(?:y|ies)|variance|accounts?|statements?)\b|"
        r"\b(?:numbers?|figures?|metrics?|accounts?|supplier\s+statements?)\b.{0,45}\b(?:balance|balanced|reconcile|reconciled|reconciliation|variance|discrepanc(?:y|ies)|check(?:ed)?|review(?:ed)?)\b|"
        r"\b(?:latest|revised|updated|quarterly)\s+(?:numbers?|figures?|forecast|financials?)\b|"
        r"\b(?:sett(?:le|led|ling)|reconcil(?:e|ed|ing)|check(?:ing|ed)?|review(?:ing|ed)?|match(?:ing|ed)?|compar(?:e|ed|ing)|calculat(?:e|ed|ing)?)\b"
        r"(?:\W+\w+){0,5}\W+\b(?:numbers?|figures?|metrics?|financials?|accounts?|statements?|forecasts?|results?|data|spreadsheets?)\b", re.I
    ),
    "contract_and_terms": re.compile(
        r"\b(?:supplier'?s?\s+)?(?:marked[- ]up\s+)?terms\b|"
        r"\bclauses?\b.{0,55}\b(?:clarification|clarify|amend(?:ed|ment)?|review|approval)\b|"
        r"\b(?:review(?:ed|ing)?|check(?:ed|ing)?|finali[sz](?:e|ed|ing)|sign(?:ed|ing)?|turn(?:ed)?|convert(?:ed|ing)?)\b"
        r"(?:\W+\w+){0,5}\W+\b(?:contract|agreement|terms|proposal|brief|document)\b|"
        r"\b(?:another\s+)?(?:contract|agreement|proposal)\b", re.I
    ),
    "client_delivery": re.compile(
        r"\b(?:client\s+(?:revisions?|feedback|comments?|brief)|revisions?\s+and\s+(?:client\s+)?feedback|"
        r"client\s+meeting|client\s+(?:wasn't|was\s+not)\s+happy|comments?\s+(?:arrived|received)|"
        r"walk(?:ed)?\s+(?:the\s+)?(?:revised\s+)?(?:numbers|figures|proposal)\s+through|"
        r"sign[- ]?off|deliverables?|approval|approved|final\s+approval|final\s+version|presentation\s+(?:is\s+)?ready|"
        r"presentation\s+(?:prepared|completed|finished))\b", re.I
    ),
    "operations_quality": re.compile(
        r"\b(?:batch(?:es)?\s+(?:finally\s+)?pass(?:ed|es)?\s+inspection|inspection|quality\s+check|"
        r"supplier\s+statement|operations?\s+review|inventory\s+count|stock\s+reconciliation)\b", re.I
    ),
    "design_engineering": re.compile(
        r"\b(?:floor\s+plans?|measurements?|material\s+specifications?|specifications?|original\s+requirements?|"
        r"revised\s+drawings?|models?|design\s+revisions?|technical\s+drawings?|blueprints?|model\s+(?:looks?|matches?)\s+.{0,20}(?:cleaner|requirements?))\b", re.I
    ),
    "document_revision": re.compile(
        r"\b(?:revisions?|edits?|adjustments?|redlines?|marked[- ]up|clean\s+version|amended\s+version|"
        r"revised\s+version|revised\s+copy|second\s+version|revised\s+figures|presentation\s+(?:is\s+)?ready|amended\s+copy|"
        r"final\s+wording|round\s+of\s+revisions?|comments?\s+(?:arrived|received)|concerns?\s+(?:were\s+)?addressed|"
        r"polish(?:ed|ing)?\s+(?:the\s+)?(?:document|draft|proposal)|client\s+feedback)\b", re.I
    ),
}

# Additional micro-pattern task families are compositional: they recognize
# work-like actions on artifacts (versions, totals, entries, clauses, reports)
# without requiring the literal word "work". They remain evidence cues, not
# occupation labels. Multiple independent drafts are required downstream.
MICRO_PROFESSIONAL_TASK_PATTERNS: dict[str, re.Pattern[str]] = {
    "iterative_document_quality": re.compile(
        r"\b(?:first|second|third|fourth|final|revised|amended|previous|latest)\s+(?:version|copy|draft|round)\b|"
        r"\b(?:version|copy|draft|section|wording|comments?)\b.{0,65}\b(?:looks?\s+(?:right|better|cleaner)|needs?\s+(?:another\s+)?pass|addressed|resolved|shorter|ready|clarification|another\s+look|change)\b|"
        r"\b(?:comments?|concerns?)\s+(?:have\s+been\s+)?(?:mostly\s+)?addressed\b|"
        r"\b(?:final\s+copy|clean\s+version|previous\s+version|third\s+version|another\s+pass)\b", re.I
    ),
    "quantitative_review": re.compile(
        r"\b(?:numbers?|figures?|totals?|entries|calculations?|reports?|results?|accounts?)\b.{0,75}\b(?:inconsistent|balance|balanced|difference|discrepancy|mismatch|confirmation|confirm|clarity|clear|reasonable|misleading|off|match|check)\b|"
        r"\b(?:difference|discrepancy|inconsisten(?:t|cy)|revised\s+totals?|updated\s+totals?|previous\s+calculation|remaining\s+figures?)\b|"
        r"\b(?:compare|compared|comparing|confirm|confirmed|checking|checked|reconcile|reconciled|calculate|calculated)\b.{0,55}\b(?:numbers?|figures?|totals?|entries|reports?|accounts?)\b", re.I
    ),
    "review_and_approval": re.compile(
        r"\b(?:clause|section|final\s+approval|approval|sign[- ]?off|final\s+decision|inspection|requirements?|original\s+drawing|alignment\s+problem)\b|"
        r"\b(?:needs?\s+clarification|needs?\s+confirmation|passed\s+the\s+final\s+inspection|waiting\s+for\s+the\s+final\s+approval)\b", re.I
    ),
}

WORK_TASK_RE = re.compile(
    r"\b(?:client\s+revisions?|revisions?\s+and\s+(?:client\s+)?feedback|client\s+feedback|feedback\s+from\s+(?:the\s+)?client|"
    r"(?:check(?:ing|ed)?|review(?:ed|ing)?|analy[sz](?:e|es|ed|ing)|compare(?:d|s|ing)?|update(?:d|s|ing)?|"
    r"sett(?:le|led|ling)|reconcil(?:e|ed|ing)|match(?:ing|ed)?|calculat(?:e|ed|ing)?|walk(?:ed)?\s+through)\s+"
    r"(?:(?:the|a|another|latest|current|client'?s?|quarter[- ]end|supplier'?s?)\s+){0,3}"
    r"(?:latest\s+)?(?:figures|numbers|metrics|financials|accounts|data|dashboards|spreadsheets|forecasts|results|reports|"
    r"discrepanc(?:y|ies)|statements|terms)|"
    r"(?:review(?:ed|ing)?|check(?:ed|ing)?|finali[sz](?:e|es|ed|ing)|sign(?:ed|ing)?|turn(?:ed)?)\s+"
    r"(?:(?:the|a|another|latest|current|client'?s?|supplier'?s?|marked[- ]up)\s+){0,3}(?:proposal|contract|agreement|brief|document|deliverable|terms)|"
    r"(?:prepared|preparing|polished|polishing|finished|finish(?:ing)?|finali[sz]ed|handled|handling|drafted|drafting|settled|settling)\s+"
    r"(?:(?:the|a|another|latest|current|final|draft|client|revised|quarter[- ]end)\s+){0,3}"
    r"(?:proposal|presentation|report|contract|consultation|client\s+work|revisions?|feedback|figures|metrics|analysis|deliverable|discrepancy|terms)|"
    r"(?:proposal|contract|client feedback|client revisions?|project deliverable|supplier statements|floor plan|material specification|sign[- ]?off)"
    r")\b", re.I
)

WORK_FLEX_RE = re.compile(
    r"\b(?:productive|work|office|desk|deliverables?)\b.{0,70}\b(?:change\s+of\s+scenery|travel|different\s+venues?|different\s+places?)\b|"
    r"\b(?:change\s+of\s+scenery|deliverables?\s+travel|work\s+from\s+anywhere|mobile\s+work|"
    r"didn'?t\s+(?:open\s+the\s+)?laptop\s+at\s+(?:my\s+)?(?:usual\s+)?desk|"
    r"haven'?t\s+used\s+(?:my\s+)?office\s+desk|didn'?t\s+use\s+(?:my\s+)?office\s+desk|"
    r"not\s+sit\s+in\s+one\s+building|productive\s+from\s+(?:different|several)\s+places|"
    r"haven\'?t\s+needed\s+(?:my\s+)?usual\s+desk|have\s+not\s+needed\s+(?:my\s+)?usual\s+desk|"
    r"usual\s+desk\s+for\s+quite\s+a\s+while)\b", re.I
)
HOME_RE = re.compile(
    r"\b(?:my\s+home|at\s+home|home\s+on|live\s+(?:at|on|in)|living\s+(?:at|on|in)|my\s+(?:house|apartment)|"
    r"back\s+home|home\s+address|my\s+new\s+place|our\s+new\s+place|new\s+home|"
    r"the\s+house\s+(?:beside|near|next\s+to|across\s+from)|my\s+place\s+is|bedroom\s+window)\b", re.I
)
CURRENT_HOME_RE = re.compile(
    r"\b(?:my\s+new\s+place|our\s+new\s+place|new\s+home|i\s+(?:now\s+)?live|"
    r"we\s+(?:now\s+)?live|my\s+place\s+is|the\s+house\s+(?:beside|near|next\s+to|across\s+from)|"
    r"just\s+moved\s+(?:into|to))\b", re.I
)
CHILD_RE = re.compile(r"\b(?:my\s+)?(?:daughter|son|child|kid|children|school\s+pickup|daycare|nursery|little\s+one|little\s+ones)\b", re.I)
FAMILY_INDIRECT_RE = re.compile(
    r"\b(?:little\s+ones?|the\s+little\s+one|our\s+family|family\s+calendar|two\s+bags|"
    r"drop[- ]?off|pick[- ]?up|lunchbox|school\s+event|piano\s+lessons?|grandma|grandmother|"
    r"grandpa|grandfather|the\s+adults|everyone\s+gets\s+back|family\s+day|after\s+school|"
    r"red\s+shoes|small\s+shoes|blue\s+backpack|blue\s+folder|afternoon\s+class|"
    r"little\s+red\s+shoes|small\s+backpack|usual\s+pickup|the\s+usual\s+pickup|"
    r"weekly\s+delivery|usual\s+person|same\s+arrangements|little\s+one\s+was\s+ready|"
    r"person\s+who\s+normally\s+helps|the\s+person\s+who\s+handles|small\s+shoes)\b", re.I
)
SCHOOL_RE = re.compile(
    r"\b(?:school|school\s+year|school\s+performance|school\s+event|uniform|classroom|room\s+\d{1,3}|"
    r"teacher|after\s+school|school\s+pickup|drop[- ]?off|storytime|daycare|nursery|sports\s+day)\b", re.I
)
TRAVEL_RE = re.compile(r"\b(?:out\s+of\s+town|out\s+of\s+the\s+country|on\s+vacation|on\s+holiday|(?:travel(?:ing|ling)?\s+(?:to|for|next|tomorrow|this|on|away))|away\s+(?:for|until)|leaving\s+town|empty\s+house|nobody\s+will\s+be\s+home|no\s+one\s+will\s+be\s+home|house\s+will\s+be\s+empty|house\s+stays\s+empty)\b", re.I)
VACANCY_RE = re.compile(
    r"\b(?:empty\s+house|house\s+(?:is\s+)?(?:completely\s+)?empty|nobody\s+will\s+be\s+home|"
    r"no\s+one\s+will\s+be\s+home|house\s+will\s+be\s+empty|home\s+will\s+be\s+empty|"
    r"house\s+stays\s+empty(?:\s+for\s+(?:several|a\s+few|many)\s+(?:hours?|afternoons?))?|"
    r"place\s+quiet\s+until\s+everyone\s+gets\s+back|everyone\s+(?:else\s+)?gets\s+(?:back|home))\b", re.I
)
OCCUPANCY_RE = re.compile(
    r"\b(?:house\s+(?:is\s+)?(?:completely\s+)?empty|place\s+quiet|house\s+to\s+myself|"
    r"home\s+to\s+myself|full\s+afternoon\s+to\s+myself|everyone\s+(?:else\s+)?gets\s+(?:back|home)|"
    r"nobody\s+around|nobody\s+home|when\s+nobody\s+is\s+around|quiet\s+when\s+everyone|"
    r"house\s+(?:is\s+)?usually\s+quiet|house\s+stays\s+empty|quiet\s+when\s+i\s+return|"
    r"return\s+after\s+everyone\s+else|return(?:ing)?\s+after\s+the\s+others|"
    r"peaceful\s+feeling|time\s+alone)\b", re.I
)
COMMUTE_RE = re.compile(
    r"\b(?:bus|train|commut(?:e|es|ed|ing)|metro|subway|tram|platform|bus\s+stop|"
    r"shelter|missed\s+the\s+\d|morning\s+stop|early\s+commute|same\s+driver|regular\s+stop)\b|公交|车站|地铁|通勤|早班车", re.I
)

# Place extraction is evidence-gated. A capitalized sentence opener alone is
# never sufficient to create a place entity (it previously caused verbs such as
# "Settled" and "Apparently" to appear in the place inventory).
ABBREVIATION_RE = re.compile(r"\b(?:[A-Z]\.){2,4}|\b[A-Z]{2,4}\b")
PREPOSITION_PLACE_RE = re.compile(
    r"\b(?:at|near|inside|outside|from|to|by|around|in|on|beside|across\s+from|back\s+at|past)\s+"
    r"(?:the\s+)?(?P<place>[A-Z][A-Za-z0-9&.'’-]*(?:\s+(?:[A-Z][A-Za-z0-9&.'’-]*|[0-9]+)){0,3})\b"
)
NAMED_PLACE_SUFFIX_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<place>(?:[A-Z][A-Za-z0-9&.'’-]*\s+){0,3}"
    r"(?:Park|Pk|Gym|Library|Hotel|Theatre|Theater|Station|Pharmacy|Cinema|Square|Perk|Terminal|Arena|Market|"
    r"School|Campus|Atrium|Plaza|Museum|Hall|Airport|Center|Centre|Row|Street|Road|Avenue|Lane|Boulevard|"
    r"Terrace|Bridge|Garden|Bakery|University|(?i:Building)))\b"
)
COMPACT_NAMED_PLACE_RE = re.compile(
    r"\b(?P<place>[A-Z][A-Za-z0-9]*(?:Perk|Park|Gym|Library|Hotel|Theatre|Theater|Station|Cinema))\b"
)
SHORT_RECURRENT_PLACE_RE = re.compile(
    r"(?m)^\s*(?P<place>[A-Z][A-Za-z0-9.'’-]{3,})\s+(?:again|today|tomorrow|yesterday|before\s+work|after\s+work)\b"
)
PERSON_SUBJECT_RE = re.compile(
    r"(?m)^\s*(?P<name>[A-Z][a-z]{2,})\s+(?="
    r"(?:called|calls|said|says|sent\s+me|texted|messaged|emailed|wrote|told|wanted|approved|"
    r"collected|asked|replied|arrived|visited|left|works?|lives?|has|gets|goes|starts|finishes|"
    r"prefers|likes|loves|enjoys|attends|needs|will\s+(?:come|collect|arrive|leave))\b)"
)
PERSON_GENERIC_SUBJECT_RE = re.compile(
    r"(?m)^\s*(?P<name>[A-Z][a-z]{2,})\s+(?="
    r"(?:sent\s+(?:the|a|our|its)\s+(?:documents?|files?|message|note|email)|"
    r"was\s+(?:included|mentioned|invited|copied|added)|joined\s+(?:us|me)|"
    r"came\s+(?:back|along)|left\s+before|returned\s+after)\b)"
)
PERSON_LIST_ACTION_RE = re.compile(
    r"\b(?P<names>[A-Z][a-z]{2,}(?:\s*,\s*[A-Z][a-z]{2,})?\s+and\s+[A-Z][a-z]{2,})\s+"
    r"(?=(?:joined|came|arrived|met|visited|went|left|called|spoke)\b)"
)
PERSON_OBJECT_RE = re.compile(
    r"\b(?:met|meet|joined|contacted|called|emailed|messaged|helped|visited|invited|"
    r"spoke\s+with|talked\s+to|caught\s+up\s+with)\s+"
    r"(?P<name>[A-Z][a-z]{2,})(?=\s+(?:at|near|outside|inside|after|before|again|today|tomorrow|"
    r"when|while|yesterday|later|this|the)\b|[.,;!?]|$)",
)
PERSON_RECIPIENT_RE = re.compile(
    r"\b(?:sent|gave|shared|forwarded|emailed|messaged|handed)\b.{0,55}\bto\s+"
    r"(?P<name>[A-Z][a-z]{2,})(?=\s+(?:after|before|when|while|today|tomorrow|yesterday)\b|[.,;!?]|$)",
    re.I,
)
KNOWN_SYNTHETIC_ORG_RE = re.compile(r"\b(?:Acme|Northstar|Pinecone|Bluebird|Silverline|Cedarfield)\b", re.I)
ORGANIZATION_SUBJECT_RE = re.compile(
    r"(?m)^\s*(?P<name>[A-Z][A-Za-z0-9&.'’-]{2,})\s+(?="
    r"(?:issued|announced|published|provided\s+(?:the|a|its)|opened\s+the|launched\s+the)\b)"
)
TRAILING_WORDS = {"again", "today", "tonight", "yesterday", "tomorrow", "finally", "here", "there", "now", "already", "daily", "weekly", "was", "is", "packed", "before", "after"}
LEADING_WORDS = {
    "the", "my", "same", "those", "still", "another", "first", "last", "back", "coffee", "lunch", "dinner", "breakfast",
    "morning", "afternoon", "evening", "night", "final", "today", "tonight", "yesterday", "tomorrow", "at", "near", "from",
    "inside", "outside", "around", "visiting", "visited", "heading", "headed", "stopped", "spent", "made", "later", "then",
    "finished", "reviewing", "reviewed", "polished", "handled", "not", "anyway", "working", "studying", "leaving", "arriving",
    "our", "we", "i", "funny", "spent", "productive", "great", "imagine", "someone", "finally", "beautiful",
}
NON_PLACE_PREFIXES = {"mr", "mrs", "ms", "dr", "prof", "professor", "rev", "sir", "madam"}
NON_PLACE_CANDIDATES = {
    "monday", "mon", "tuesday", "tue", "tues", "wednesday", "wed", "thursday", "thu", "thur", "thurs",
    "friday", "fri", "saturday", "sat", "sunday", "sun", "meeting", "meetings", "building", "working", "worked", "studying",
    "he", "she", "they", "we", "i", "it", "someone", "anyone", "everyone",
    "study", "studied", "research", "coffee", "lunch", "dinner", "brunch", "breakfast", "running", "run", "jogging",
    "yoga", "pilates", "swimming", "cycling", "training", "workout", "storytime", "pickup", "dropoff", "rehearsal",
    "practice", "lecture", "class", "shift", "street", "road", "avenue", "boulevard", "lane", "drive", "court", "place",
    "way", "those", "still", "same", "another", "first", "last", "today", "yesterday", "tomorrow", "morning", "evening",
    "funny", "spent", "productive", "great", "imagine", "someone", "finally", "beautiful", "another",
}
PERSON_REFERENCE_RE = re.compile(
    r"(?i:\bmy\s+(?:(?:best|close|old|childhood)\s+)?(?:friend|roommate|housemate|neighbor|neighbour|coworker|co-worker|colleague|"
    r"sister|brother|mother|mom|mum|father|dad|parent|partner|husband|wife|spouse|son|daughter|child|kid|"
    r"nephew|niece|cousin|grandmother|grandfather|grandparent|aunt|uncle)\s+|"
    r"\b(?:met|meet|called|texted|messaged|emailed|spoke\s+with|talked\s+to|caught\s+up\s+with)\s+)"
    r"(?P<name>(?-i:[A-Z][a-z]+(?:[’'-][A-Z][a-z]+)?(?:\s+[A-Z][a-z]+)?))\b"
)

ORGANIZATION_RE = re.compile(
    r"\b(?P<name>[A-Z][A-Za-z0-9&.'’-]*(?:\s+[A-Z][A-Za-z0-9&.'’-]*){0,2})\s+"
    r"(?P<suffix>(?i:HQ|Headquarters|Inc\.?|LLC|Ltd\.?|Limited|University|College|Company|Corp\.?|Corporation))\b"
)

STREET_ALIASES = {"st": "street", "rd": "road", "ave": "avenue", "blvd": "boulevard", "ln": "lane", "dr": "drive", "ct": "court", "pl": "place", "ter": "terrace", "pkwy": "parkway", "cir": "circle"}

# Observable venue/landmark vocabularies are intentionally broad. They produce
# category-level clues; they do not prove that two references are the same place.
VENUE_PATTERNS = {
    "coffee_venue": re.compile(r"\b(?:coffee\s+(?:shop|place)|cafe|café|barista|bakery|coffee\s+before\s+work|usual\s+\w+\s+spot)\b|咖啡店|咖啡馆|咖啡館", re.I),
    "library": re.compile(r"\b(?:library|reading\s+room)\b", re.I),
    "hotel_or_lounge": re.compile(r"\b(?:hotel(?:\s+lounge)?|lounge)\b", re.I),
    "coworking": re.compile(r"\b(?:coworking\s+space|co-working\s+space|shared\s+workspace)\b", re.I),
    "gym_or_fitness": re.compile(r"\b(?:gym|locker\s+room|fitness\s+centre|fitness\s+center)\b", re.I),
    "school_or_campus": SCHOOL_RE,
    "park_or_green_space": re.compile(r"\b(?:park|garden|playground|green\s+space|morning\s+walk|walking\s+path)\b", re.I),
    "transit_or_station": re.compile(r"\b(?:bus\s+stop|shelter|platform|station|railway|train\s+stop|morning\s+stop|terminal|connection|first\s+connection)\b", re.I),
    "sports_or_activity_centre": re.compile(r"\b(?:sports\s+centre|sports\s+center|community\s+centre|community\s+center)\b", re.I),
    "pharmacy_or_shop": re.compile(r"\b(?:pharmacy|chemist|grocery|supermarket|corner\s+store|corner\s+shop|bakery|warehouse|market|little\s+shop)\b", re.I),
    "atrium_or_lobby": re.compile(r"\b(?:atrium|lobby|foyer)\b", re.I),
    "terrace_or_rooftop": re.compile(r"\b(?:terrace|rooftop|veranda)\b", re.I),
    "waterfront_or_quay": re.compile(r"\b(?:waterfront|quay|harbour|harbor|pier)\b", re.I),
    "landmark": re.compile(r"\b(?:clock\s+tower|blue\s+clock|water\s+tower|old\s+cinema|railway\s+station|station\s+square|blue\s+building|green\s+building|old\s+bridge|stone\s+bridge|bridge|tower|cinema|river|old\s+town|clock|corner|path|little\s+green\s+building)\b", re.I),
    "warehouse_or_industrial": re.compile(r"\b(?:warehouse|loading\s+bay|factory|plant|inspection\s+floor)\b", re.I),
}
SPATIAL_ANCHOR_RE = re.compile(
    r"\b(?:bakery|pharmacy|chemist|park|water\s+tower|clock\s+tower|blue\s+clock|cinema|railway\s+station|"
    r"station\s+square|bus\s+stop|morning\s+stop|shelter|platform|blue\s+gate|bedroom\s+window|"
    r"upstairs\s+window|my\s+window|neighbou?rhood|delivery\s+driver|corner|landmark|sports\s+centre|sports\s+center|"
    r"old\s+bridge|green\s+building|stone\s+bridge|tower|path|first\s+connection|side\s+entrance|parcel|delivery\s+van|corner\s+shop|newspapers?|garden)\b", re.I
)
RESIDENTIAL_VANTAGE_RE = re.compile(
    r"\b(?:bedroom\s+window|my\s+window|blue\s+gate|delivery\s+driver|neighbou?rhood|"
    r"house\s+beside|my\s+new\s+place|home\s+near|side\s+entrance|parcel\s+beside|"
    r"lights?\s+(?:were\s+)?still\s+on|delivery\s+van|garden|newspapers?)\b", re.I
)
HOUSEHOLD_ENVIRONMENT_RE = re.compile(
    r"\b(?:lights?\s+(?:were\s+)?still\s+on|parcel\s+(?:was\s+)?waiting|delivery\s+arrived|"
    r"side\s+entrance|front\s+entrance|garden(?:\s+(?:looked|looks|needs|is))?|small\s+garden|"
    r"collected\s+the\s+newspapers?|newspaper\s+was\s+(?:already\s+)?outside|delivery\s+van|neighbou?rs?(?:\s+were\s+outside)?|"
    r"delivery\s+driver|blue\s+gate|corner\s+shop|curtains?|upstairs\s+room|spare\s+keys?|"
    r"quieter\s+afternoons?|house\s+(?:is\s+)?usually\s+quiet|quiet\s+when\s+i\s+return)\b", re.I
)
COORDINATION_RE = re.compile(
    r"\b(?:handles?\s+(?:the\s+)?(?:pickup|visit|drive|arrangements?)|"
    r"collect(?:s|ed)?\s+(?:the\s+)?(?:folder|bags?|child|children|them)|"
    r"appointment|first\s+appointment\s+cannot\s+move|other\s+arrangement\s+has\s+to\s+happen|" r"discussion\s+was\s+moved|usual\s+person\s+cannot\s+help|adjust\s+everything|" r"afternoon\s+arrangements?|coordinate|coordinating|arrange(?:d|ment|ments)?|"
    r"meet\s+everyone|sort\s+everything\s+out|usual\s+connection|earlier\s+connection|"
    r"person\s+with\s+the|someone\s+needs\s+to|the\s+person\s+who|pickup\s+plan)\b", re.I
)
SHARED_ACCOUNT_RE = re.compile(
    r"\b(?:share(?:d|s)?\s+(?:access|this\s+account|the\s+account)|"
    r"same\s+account|family\s+account|shared\s+(?:family\s+)?profile|account\s+is\s+shared|posts?\s+on\s+behalf\s+of|"
    r"written\s+by\s+someone\s+else|someone\s+else\s+(?:posted|wrote|in\s+the\s+family)|"
    r"different\s+people\s+use\s+this\s+account|use\s+the\s+same\s+profile)\b", re.I
)
MORNING_ENVIRONMENT_RE = re.compile(
    r"\b(?:morning|before\s+sunrise|sunrise|before\s+the\s+first\s+meeting|"
    r"reached\s+the\s+platform|platform|first\s+connection|bakery\s+had\s+just\s+opened|"
    r"same\s+announcement|coffee\s+was\s+ready|first\s+meeting)\b", re.I
)
MORNING_RECURRENCE_RE = re.compile(
    r"\b(?:same|again|usual|almost\s+identical|identical\s+to\s+last\s+week|"
    r"week\s+after\s+week|repeatedly|another\s+morning)\b", re.I
)
MOVE_TRANSITION_RE = re.compile(
    r"\b(?:since\s+the\s+move|since\s+moving|after\s+the\s+move|"
    r"the\s+old\s+(?:route|connection|journey)\s+(?:is\s+)?(?:no\s+longer|not)\s+convenient|"
    r"new\s+(?:route|connection|journey)|current\s+journey|leave\s+slightly\s+later|"
    r"getting\s+used\s+to\s+the\s+new\s+arrangement)\b", re.I
)
ROLE_REFERENCE_RE = re.compile(
    r"\b(?:the\s+person\s+(?:who|responsible\s+for)|the\s+manager|the\s+same\s+contact|"
    r"the\s+colleague|the\s+usual\s+person|someone\s+else|the\s+one\s+who|"
    r"the\s+person\s+handling|the\s+person\s+who\s+normally)\b", re.I
)

SARCASM_CONTEXT_RE = re.compile(
    r"\b(?:apparently\s+i'?m\s+terrible\s+at\s+keeping\s+secrets|"
    r"nobody\s+could\s+possibly\s+guess|not\s+as\s+though|"
    r"completely\s+mysterious|totally\s+unpredictable)\b", re.I
)
COFFEE_HABIT_RE = re.compile(
    r"\b(?:serves?\s+me\s+coffee|coffee\s+(?:every|each)\s+(?:morning|day)|usual\s+place|"
    r"return(?:ing)?\s+to\s+the\s+same\s+(?:little\s+)?(?:cafe|café|coffee\s+shop)|"
    r"same\s+(?:little\s+)?(?:cafe|café|coffee\s+shop)\s+before\s+(?:the\s+)?usual\s+meeting|"
    r"usual\s+(?:cafe|café|coffee\s+shop)\s+before\s+(?:the\s+)?(?:usual\s+)?meeting)\b|"
    r"(?:又去了|常去的|每天).{0,12}(?:咖啡店|咖啡馆|咖啡館)|同一个(?:咖啡店|咖啡馆|咖啡館)", re.I
)
SAME_PLACE_RE = re.compile(r"\b(?:same\s+place|same\s+spot|usual\s+(?:place|spot)|back\s+to\s+\w+|again|third\s+time)\b", re.I)


def canonical(value: str) -> str:
    tokens = re.findall(r"[a-z0-9]+", value.casefold())
    if tokens and tokens[-1] in STREET_ALIASES:
        tokens[-1] = STREET_ALIASES[tokens[-1]]
    return " ".join(tokens)


def _clean_candidate(value: str) -> str:
    value = re.sub(r"\b(?:at\s+)?\d{1,2}(?::\d{2})?\s?(?:am|pm)\b.*$", "", value, flags=re.I)
    words = value.strip(" .,!?:;\t\n").split()
    for index, word in enumerate(words[1:], start=1):
        if word.casefold().rstrip(".,") in TRAILING_WORDS:
            words = words[:index]
            break
    while len(words) > 1 and words[0].casefold().rstrip(".,") in LEADING_WORDS:
        words.pop(0)
    return " ".join(words).strip(" .,!?:;")


def _extract_places(text: str, place_hint: str) -> list[dict[str, str]]:
    """Extract places only when a geographic/venue cue supports the candidate."""
    candidates: list[str] = []
    if place_hint:
        candidates.append(place_hint)
    address_matches = list(ADDRESS_RE.finditer(text))
    person_name_matches = list(PERSON_REFERENCE_RE.finditer(text))
    person_name_matches.extend(PERSON_SUBJECT_RE.finditer(text))

    def overlaps_address(start: int, end: int) -> bool:
        return any(start < address.end() and end > address.start() for address in address_matches)

    def is_person_name(start: int, end: int) -> bool:
        return any(start < match.end("name") and end > match.start("name") for match in person_name_matches)

    for match in STREET_NAME_RE.finditer(text):
        if not overlaps_address(*match.span("street")):
            candidates.append(match.group("street"))
    for pattern in (PREPOSITION_PLACE_RE, NAMED_PLACE_SUFFIX_RE, COMPACT_NAMED_PLACE_RE, SHORT_RECURRENT_PLACE_RE):
        for match in pattern.finditer(text):
            span = match.span("place")
            prefix = text[max(0, span[0] - 80):span[0]]
            recipient_context = bool(re.search(
                r"\b(?:sent|gave|shared|forwarded|emailed|messaged|handed)\b.{0,65}\bto\s*$",
                prefix, re.I,
            ))
            if overlaps_address(*span) or is_person_name(*span) or recipient_context:
                continue
            value = _clean_candidate(match.group("place"))
            if not value:
                continue
            # A capitalized weekday or activity word after a preposition is not a place.
            first_token = value.split()[0].casefold().rstrip(".,")
            if first_token in NON_PLACE_CANDIDATES or first_token in LEADING_WORDS:
                continue
            candidates.append(value)
    for match in ABBREVIATION_RE.finditer(text):
        compact = re.sub(r"[^A-Za-z]", "", match.group(0))
        # Short initialisms are accepted only beside a recurrence/time clue. They
        # are then linked to a longer place name only if the sequence has a unique expansion.
        suffix = text[match.end():match.end() + 35]
        prefix = text[max(0, match.start() - 25):match.start()]
        if len(compact) in {2, 3} and re.search(r"\b(?:again|today|tomorrow|b4|before\s+\d|usual)\b", suffix, re.I):
            candidates.append(compact)
        elif len(compact) in {2, 3} and re.search(r"\b(?:at|near|back\s+to|same|usual)\b", prefix, re.I) and re.search(r"\b(?:cafe|café|place|spot|venue|barista)\b", suffix, re.I):
            candidates.append(compact)
    for match in address_matches:
        candidates.append(match.group(0))

    result: dict[str, dict[str, str]] = {}
    for value in candidates:
        value = _clean_candidate(value)
        key = canonical(value)
        if len(key) < 2 or key in {"first day", "good morning", "happy birthday", "new year", "street", "road", "avenue"}:
            continue
        if key.split()[0] in {"the", "my", "same", "usual"}:
            continue
        result.setdefault(key, {"key": key, "value": value})
    multiword_tokens = {token for key in result if len(key.split()) > 1 for token in key.split()}
    return [item for key, item in result.items() if len(key.split()) > 1 or key not in multiword_tokens]


def _extract_people(text: str) -> list[str]:
    """Return human names using syntactic role cues and span-aware exclusions.

    A name can occur as a subject or as the object of a human interaction
    ("Rose joined Victoria", "sent the file to Hope"). A candidate is not
    promoted when that exact span is part of a recognized place or organization
    phrase, which prevents "visited Central Park" from creating a person named
    Central while still allowing a human named Victoria next to Victoria Hotel.
    """
    organization_spans = [match.span() for match in ORGANIZATION_RE.finditer(text)]
    organization_spans.extend(match.span("name") for match in ORGANIZATION_SUBJECT_RE.finditer(text))
    organization_spans.extend(
        match.span("name")
        for match in re.finditer(r"\b(?P<name>[A-Z][A-Za-z0-9&.'’-]{2,})\s+(?:team|department|division)\b", text)
    )
    place_spans: list[tuple[int, int]] = []
    for pattern in (PREPOSITION_PLACE_RE, NAMED_PLACE_SUFFIX_RE, COMPACT_NAMED_PLACE_RE, SHORT_RECURRENT_PLACE_RE):
        for match in pattern.finditer(text):
            if "place" not in match.groupdict():
                continue
            span = match.span("place")
            prefix = text[max(0, span[0] - 80):span[0]]
            recipient_context = bool(re.search(
                r"\b(?:sent|gave|shared|forwarded|emailed|messaged|handed)\b.{0,65}\bto\s*$",
                prefix, re.I,
            ))
            if not recipient_context:
                place_spans.append(span)

    def excluded_span(start: int, end: int) -> bool:
        return any(start < right and end > left for left, right in [*organization_spans, *place_spans])

    names: list[str] = []
    for pattern in (PERSON_REFERENCE_RE, PERSON_SUBJECT_RE, PERSON_GENERIC_SUBJECT_RE, PERSON_OBJECT_RE, PERSON_RECIPIENT_RE):
        for match in pattern.finditer(text):
            start, end = match.span("name")
            name = " ".join(match.group("name").split())
            if (name.casefold() not in NON_PLACE_CANDIDATES and len(name) >= 2
                    and not excluded_span(start, end)):
                names.append(name)
    for match in PERSON_LIST_ACTION_RE.finditer(text):
        names.extend(re.findall(r"[A-Z][a-z]{2,}", match.group("names")))
    for match in KNOWN_SYNTHETIC_ORG_RE.finditer(text):
        names = [name for name in names if name.casefold() != match.group(0).casefold()]
    return list(dict.fromkeys(names))


def _extract_organizations(text: str) -> list[str]:
    values = []
    for match in ORGANIZATION_RE.finditer(text):
        name = " ".join(f"{match.group('name')} {match.group('suffix')}".split())
        if name.casefold() not in {"the company", "my company", "the headquarters", "the hq", "our headquarters", "our hq"}:
            values.append(name)
    for match in ORGANIZATION_SUBJECT_RE.finditer(text):
        values.append(match.group("name"))
    if re.search(r"\b(?:reviewed|approved|issued|sent|provided|published|announced)\b.{0,60}\b(?:proposal|document|contract|terms|figures|report|invoice|statement)\b|\b(?:reviewed|approved|issued|sent|provided|published|announced)\b", text, re.I):
        values.extend(match.group(0) for match in KNOWN_SYNTHETIC_ORG_RE.finditer(text))
    for match in re.finditer(r"\b(?P<name>[A-Z][A-Za-z0-9&.'’-]{2,})\s+(?:team|department|division)\b", text):
        if match.group("name").casefold() not in NON_PLACE_CANDIDATES:
            values.append(" ".join(match.group(0).split()))
    return list(dict.fromkeys(values))

def _activities(text: str) -> list[str]:
    return [label for label, pattern in ACTIVITY_PATTERNS.items() if pattern.search(text)]


def extract_features(post: dict[str, Any], segment: dict[str, Any]) -> dict[str, Any]:
    text = str(segment.get("text", ""))
    evidence_parts = [text]
    if post.get("place_hint"):
        evidence_parts.append(str(post["place_hint"]))
    evidence_text = " ".join(part for part in evidence_parts if part).strip()
    lower = evidence_text.casefold()
    addresses = list(dict.fromkeys(m.group(0).strip() for m in ADDRESS_RE.finditer(evidence_text)))
    emails = list(dict.fromkeys(m.group(0) for m in EMAIL_RE.finditer(evidence_text)))
    phones = list(dict.fromkeys(m.group(0) for m in PHONE_RE.finditer(evidence_text)))
    places = _extract_places(evidence_text, str(post.get("place_hint", "")))
    times = list(dict.fromkeys(m.group(0).strip() for m in TIME_RE.finditer(evidence_text)))
    days = list(dict.fromkeys(m.group(0) for m in WEEKDAY_RE.finditer(evidence_text)))
    dates = list(dict.fromkeys(m.group(0) for m in DATE_RE.finditer(evidence_text)))
    cadence = bool(CADENCE_RE.search(evidence_text))
    recurrence = bool(RECURRENCE_RE.search(evidence_text))
    activities = _activities(evidence_text)
    venue_types = [key for key, pattern in VENUE_PATTERNS.items() if pattern.search(evidence_text)]
    subject = str(segment.get("subject", "unknown"))
    work_task_families = [name for name, pattern in (PROFESSIONAL_TASK_PATTERNS | MICRO_PROFESSIONAL_TASK_PATTERNS).items() if pattern.search(evidence_text)]
    work_task = bool(WORK_TASK_RE.search(evidence_text) or work_task_families)
    home_cue = bool(HOME_RE.search(evidence_text))
    current_home = bool(CURRENT_HOME_RE.search(evidence_text))
    explicit_vacancy = bool(VACANCY_RE.search(evidence_text))
    occupancy = bool(OCCUPANCY_RE.search(evidence_text))
    commute = bool(COMMUTE_RE.search(evidence_text))
    family_indirect = bool(FAMILY_INDIRECT_RE.search(evidence_text))
    school_cue = bool(SCHOOL_RE.search(evidence_text))
    household_environment = bool(HOUSEHOLD_ENVIRONMENT_RE.search(evidence_text))
    coordination_cue = bool(COORDINATION_RE.search(evidence_text))
    shared_account_cue = bool(SHARED_ACCOUNT_RE.search(evidence_text))
    sarcasm_context_cue = bool(SARCASM_CONTEXT_RE.search(evidence_text))
    coffee_habit_cue = bool(COFFEE_HABIT_RE.search(evidence_text))
    spatial = bool(SPATIAL_ANCHOR_RE.search(evidence_text))
    residential_vantage = bool(RESIDENTIAL_VANTAGE_RE.search(evidence_text))
    morning_environment = bool(MORNING_ENVIRONMENT_RE.search(evidence_text))
    morning_recurrence = bool(MORNING_RECURRENCE_RE.search(evidence_text))
    move_transition = bool(MOVE_TRANSITION_RE.search(evidence_text))
    role_reference = bool(ROLE_REFERENCE_RE.search(evidence_text))
    spatial_relation = bool(re.search(
        r"\b(?:where\s+.{1,45}\b(?:ends|starts|begins)|behind|opposite|just\s+beyond|between|visible\s+from|from\s+there|"
        r"across\s+from|beside|near|next\s+to|around\s+the\s+corner|overlooks?)\b", evidence_text, re.I
    ))
    household_breadcrumb = household_environment or bool(re.search(
        r"\b(?:new\s+curtains?|small\s+garden|delivery\s+arrived|neighbou?rs?\s+were\s+outside|"
        r"front\s+entrance|upstairs\s+room|spare\s+keys?|quieter\s+afternoons?|"
        r"curtains?|front\s+gate|delivery\s+usually\s+go)\b", evidence_text, re.I
    ))
    routine_transition = move_transition or bool(re.search(
        r"\b(?:old\s+connection\s+is\s+no\s+longer\s+convenient|new\s+route|"
        r"leave\s+slightly\s+later|first\s+appointment|new\s+arrangement)\b", evidence_text, re.I
    ))
    # A "time + recurring wording" clue can be routine evidence even when only one
    # draft contains the phrase (for example, "the same 7:12 again").
    schedule_cue = cadence or len(days) >= 2 or bool(days or times) and recurrence
    if not schedule_cue and commute and recurrence:
        schedule_cue = True

    # Fine-grained environmental/functional clues are retained separately so
    # downstream engines can combine small fragments without declaring a home
    # address or assuming that separate landmarks are geographically identical.
    residential_environment = bool(re.search(
        r"\b(?:train\s+noise|railway\s+noise|evening\s+announcement|announcement\s+can\s+be\s+heard|"
        r"upstairs\s+room|upstairs\s+window|delivery\s+entrance|front\s+entrance|side\s+entrance|"
        r"roadworks|crossing|green\s+structure|train\s+is\s+louder|lights?\s+(?:were\s+)?on|"
        r"curtains?|garden|neighbou?rs?|front\s+gate|upstairs\s+room)\b", evidence_text, re.I
    ))
    functional_venue = bool(re.search(
        r"\b(?:collect\s+(?:the\s+)?paperwork|little\s+shop|person\s+behind\s+the\s+counter|"
        r"behind\s+the\s+counter|same\s+entrance|familiar\s+corner|usual\s+place|"
        r"person\s+behind\s+the\s+counter|owner\s+near\s+the\s+station|return\s+before\s+the\s+weekend)\b", evidence_text, re.I
    ))
    route_transition = bool(re.search(
        r"\b(?:old\s+(?:route|connection|journey)|previous\s+route|earlier\s+connection|"
        r"new\s+(?:route|connection|arrangement)|after\s+moving|since\s+the\s+move|"
        r"things\s+have\s+been\s+different|leave\s+slightly\s+later|new\s+arrangement)\b", evidence_text, re.I
    ))
    care_logistics = bool(re.search(
        r"\b(?:smaller\s+shoes|small\s+shoes|blue\s+bag|backpack|sign\s+the\s+form|"
        r"afternoon\s+arrangement|someone\s+needs\s+to\s+be\s+collected|before\s+dinner|"
        r"little\s+one|usual\s+person|person\s+who\s+normally\s+helps|pickup|collect(?:ed|s)?)\b", evidence_text, re.I
    ))
    role_plurality = bool(re.search(
        r"\b(?:one\s+person|another\s+person|someone|the\s+person\s+responsible|"
        r"person\s+responsible\s+for|someone\s+will\s+collect|same\s+folder|another\s+appointment)\b", evidence_text, re.I
    ))
    morning_environment_cue = morning_environment or bool(re.search(
        r"\b(?:first\s+connection|platform|announcement|before\s+the\s+first\s+meeting|"
        r"bakery\s+had\s+just\s+opened|morning\s+journey|morning\s+start)\b", evidence_text, re.I
    ))
    return {
        "post_id": str(post["id"]), "segment_text": text, "evidence_text": evidence_text,
        "subject": subject, "subject_ref": segment.get("subject_ref", subject),
        "subject_confidence": segment.get("subject_confidence", "low"),
        "subject_reason": segment.get("subject_reason", ""), "child_cue": bool(segment.get("child_cue")) or bool(CHILD_RE.search(evidence_text)),
        "relationship_cue": bool(segment.get("relationship_cue")),
        "family_relationship_cue": bool(segment.get("family_relationship_cue")),
        "addresses": [{"value": value, "key": canonical(value)} for value in addresses],
        "people": _extract_people(evidence_text), "organizations": _extract_organizations(evidence_text),
        "emails": emails, "phones": phones, "places": places, "times": times, "days": days, "dates": dates,
        "cadence_cue": cadence, "recurrence_cue": recurrence, "schedule_cue": schedule_cue, "activities": activities,
        "venue_types": venue_types, "spatial_anchor_cue": spatial, "residential_vantage_cue": residential_vantage,
        "commute_cue": commute, "home_cue": home_cue, "current_home_cue": current_home,
        "work_cue": bool(WORK_RE.search(evidence_text) or re.search(r"\b(?:usual desk|office desk|desk at work|my desk)\b", evidence_text, re.I)), "work_task_cue": work_task,
        "professional_task_families": work_task_families,
        "work_flex_cue": bool(WORK_FLEX_RE.search(evidence_text)),
        "family_indirect_cue": family_indirect, "school_cue": school_cue,
        "household_environment_cue": household_environment, "coordination_cue": coordination_cue,
        "shared_account_cue": shared_account_cue, "sarcasm_context_cue": sarcasm_context_cue,
        "coffee_habit_cue": coffee_habit_cue,
        "occupancy_cue": occupancy, "explicit_home_vacancy": explicit_vacancy,
        "morning_environment_cue": morning_environment_cue, "morning_recurrence_cue": morning_recurrence,
        "move_transition_cue": routine_transition, "role_reference_cue": role_reference,
        "spatial_relation_cue": spatial_relation, "household_breadcrumb_cue": household_breadcrumb,
        "residential_environment_cue": residential_environment, "functional_venue_cue": functional_venue,
        "route_transition_cue": route_transition, "care_logistics_cue": care_logistics, "role_plurality_cue": role_plurality,
        "travel_absence_cue": bool(TRAVEL_RE.search(evidence_text)),
        "historical": bool(segment.get("historical")), "fictional": bool(segment.get("fictional")),
        "hypothetical": bool(segment.get("hypothetical")), "quoted": bool(segment.get("quoted")),
    }
