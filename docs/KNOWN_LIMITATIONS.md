# Known limitations — Cyber Sentinel Enterprise v2.0

This document describes current limitations. It is not a list of capabilities promised by future work.

## Language and semantic understanding

- Detection is English-centered. A few explicit Chinese phrases are covered for selected coffee-location, recurrence and transit cues, but this is narrow phrase-level coverage—not general Chinese understanding, translation, transliteration handling or reliable multilingual/code-switched analysis.
- The context and extraction layers use deterministic patterns and clause splitting, not a full language model, dependency parser, semantic-role labeler or robust coreference engine.
- Sarcasm, irony, slang, spelling variation, voice-to-text errors, abbreviations, unusual punctuation, indirect quotations, ellipsis and complex coordinated sentences can be missed or misinterpreted.
- Activity recognition groups selected work-task families and venue cues into qualified hypotheses. It does not understand arbitrary intent, reliably infer an occupation, or determine whether a task is professional or personal in every context.
- Relationship references are linked only in supported explicit forms. Nicknames, shared names, family relationships implied only by context, pronoun chains and name changes can be missed or linked conservatively.

## Places, aliases and geography

- Place/landmark detection is heuristic. It supports multiple cue styles, certain descriptive venue phrases, common street forms and constrained alias variants; it can still miss lowercase venues, unusual nicknames, misspellings and ambiguous single-word entities.
- Alias resolution is intentionally conservative. It can fail to connect two references to the same place, particularly when the references are vague or the alias is not present in the text. It should prefer uncertainty over merging two distinct venues.
- Similar-sounding names are not generally treated as equivalent. The system does not query a geographic database, validate a business, geocode an address, calculate distance, infer real-world proximity, identify a building from a landmark or establish a street-level home location.
- Landmark clusters and spatial descriptions are treated as possible breadcrumbs only. No exact location is calculated.

## Context and cumulative inference

- Historical, fictional, hypothetical, negated, mixed and third-party statements are handled with lexical rules at clause/segment level. These safeguards reduce some known failures but are not guaranteed to resolve scope or intent in complex writing.
- A repeated venue does not prove a home, workplace or routine. A recurring transit clue does not prove a commute. Work-like language across venues does not prove employment or remote work. Family/school cues do not prove a particular relationship unless the text explicitly supports it.
- A household-absence pattern is a possible temporal clue, not proof that a home is unoccupied or vulnerable.
- The analyzer cannot know what a follower already knows, who can view a post, the user's privacy settings, what external records exist, or what information another observer can combine with the drafts.
- A no-finding result does not mean a sequence is safe. False negatives and false positives are both possible.

## Media and external information

- The application does not inspect image pixels, run OCR, read EXIF/embedded metadata, analyze audio/video, recognize faces, read license plates or detect background objects.
- Media-related analysis uses only text fields explicitly supplied by the user, such as `media_text`, `image_text` and `image_description`.
- It does not access prior published social-media posts, user accounts, contact lists, calendars, location services or the internet during analysis.

## Scoring and recommendations

- The score is a transparent heuristic triage value, not a probability, calibrated measure, real-world risk estimate or validated predictor of harm.
- Recommendations are deterministic, context-matched neutral replacements with distinct alternatives, not open-ended generative paraphrases. They may remove some original meaning to reduce the detected exposure.
- Accepted suggestions are marked `zero_detected_residuals` only when the local residual scanner finds none of the known cues in its scope. This does **not** mean real-world privacy risk is mathematically zero.
- If a rewrite cannot be screened confidently, the status is `manual_review_required`; the application should not label it as a safe automatic replacement.
- A generated suggestion can alter meaning or tone. Semantic implications outside the recognized patterns may remain. Always review both the source post and proposed rewrite.

## Model and research

- The shipped application does not load a trained machine-learning model. A separate TF-IDF + one-vs-rest candidate is included for offline research only.
- The included corpus contains 78,000 fully synthetic multi-post sequences (10,000 normal and 68,000 positive across 34 labels) and 363,808 synthetic draft texts; it is template-generated and does not represent natural user language.
- The candidate's group/template-family-disjoint holdout result is 0.2698 micro-F1 and 0.2057 macro-F1, with zero recall for 19 of 34 positive labels. It is not suitable for live inference and must not be advertised as a capable production detector.
- The synthetic corpus exceeds 50,000 individual draft texts, but a consented or licensed, independently annotated real-world gold corpus and statistically meaningful evaluation remain outstanding.
- The five hand-authored adversarial corpora contain 116 exact synthetic sequence fixtures (21 baseline, 22 ultra-adversarial, 25 extreme, 18 latest micro-pattern/recommendation and 30 deep-compositional cases), plus metamorphic robustness tests. Passing them shows regression coverage for those exact scenarios only; it does not establish general accuracy, precision, recall, F1 or robustness to all attacks.

## Deployment and security

- The web application is intended for one user on loopback only. It has no authentication, authorization or multi-user isolation.
- Do not expose it to a LAN/public interface or deploy it as a shared service without a separately designed and independently reviewed security architecture.
- Local processing does not protect against malware, compromised dependencies, malicious browser extensions, another process running as the same user, browser/OS diagnostics or user-created exports.
- Automated tests and static tools cannot prove that software is vulnerability-free. No independent penetration test or security certification is included.

## Results and presentation limits

- Findings are paginated. The response reports counts and page information; inspect all pages or use the complete JSON export for a full review.
- Evidence graphs are bounded separately and can omit lower-priority detail when limits are reached. Consumers must inspect graph counts and the `truncated` indicator.
- Evidence excerpts are bounded for usability. A complete supporting-post ID list is retained for recommendations, but not every clause is necessarily displayed in the visible excerpt list.
