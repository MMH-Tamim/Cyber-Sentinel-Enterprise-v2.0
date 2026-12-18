# Changelog — Cyber Sentinel Enterprise v2.0

## 2.0.0 — 2026-12-11

This release is named **Cyber Sentinel Enterprise v2.0**. The package version is `2.0.0`; all product-facing engine, dataset and research-candidate identifiers remain within the v2.0 release family.

### Detection and reasoning

- Expanded professional task-family reasoning so indirect finance, contracts, client revisions, inspections, specifications, deliverables and approvals can be linked across distinct venue types. The previously missed six-draft hotel/lounge, public-library, café, contract-review and unused-office sequence is now a fixed evidence-linked regression.
- Improved person/place/organization typing and added negative tests for names shared by people, venues, landmarks and organizations. Weekday names and generic activity words are excluded from person/place inventories.
- Expanded cautious inference patterns for descriptive venues, commute fragments, household/residential breadcrumbs, indirect care routines, multi-person coordination, shared-account authorship, quoted third-party content, context mixtures and selected English/Chinese code-switch phrases.
- Preserved clause-level context/subject attribution and strengthened historical/current, fictional/real, hypothetical/personal, negated and sarcasm counterexamples.
- Added duplicate-content awareness so exact copies do not become independent real-world events or inflate repeated-pattern evidence.

### Recommendations

- Improved post-specific rewrites for professional activity and other recognized risk families.
- Each affected draft receives a primary replacement and distinct alternatives where a reliable rewrite can be generated.
- Added typed-target handling so a person name is not treated as a venue or company, and a location/org cue is not indiscriminately removed from unrelated text.
- Residual screening checks known pattern families. `zero_detected_residuals` means only that the configured scanner found no residual cue; it is not a mathematical zero-risk guarantee. Uncertain cases require manual review.

### Research data and training

- Expanded the synthetic multi-post corpus to **78,000 sequences**: 10,000 normal sequences and 68,000 positive sequences across 34 risk labels.
- The corpus contains **363,808 individual synthetic draft texts** across 273 source/template groups, with no duplicate normalized sequences or missing synthetic provenance fields. The validator now measures the 50,000-post volume target using individual drafts, not sequence rows.
- Trained and bundled a TF-IDF + one-vs-rest SGD logistic research candidate with group/template-disjoint evaluation. The candidate achieved 0.2698 micro-F1 and 0.2057 macro-F1 on the synthetic holdout. It is **not approved for live inference** and is not loaded by the application because recall is weak for several labels.
- Synthetic training data is not real-user data and does not establish real-world accuracy. A consented/licensed, independently annotated real-world corpus remains necessary for empirical evaluation.

### Testing, security and packaging

- Added five fixed black-box adversarial corpora: 21 baseline, 22 ultra-adversarial, 25 extreme, 18 latest micro-pattern/recommendation and 30 deep-compositional cases (116 exact sequence fixtures), plus metamorphic tests for order reversal, duplicate injection, contradictory home timelines, evidence deletion and distractor flooding.
- Final regression suite: **239 passing tests**. Branch-aware combined coverage: **87.39%** (89.46% statement and 82.82% branch coverage).
- Retained local-only request boundaries, chunked body limits, static asset route tests, evidence pagination/integrity checks, dark/white appearance mode and archive path/manifest verification.
- Documented that Ruff, Bandit and pip-audit were unavailable in the build environment; their results are not represented as passing. Exact pinned runtime dependencies, native Windows GUI startup, manual browser accessibility and independent security review remain release follow-ups.

## Cyber Sentinel Enterprise v2.0 — current rebuild

- Added 18 latest extreme micro-pattern and recommendation fixtures as permanent automated regressions, including low-signal professional workflows, descriptive residential/venue breadcrumbs, environmental commute cues, move transitions, shared-account ambiguity, typed entity collisions and zero-recognized-residual rewrite checks.
- Added separate low-confidence findings for environmental morning routines, move-related routine changes, role-based contacts, indirect household coordination and household occupancy/absence; the text explicitly states uncertainty rather than asserting identities or addresses.
- Tightened person/place/organization separation; the generic word “building” is not promoted to a named place, while “Victoria building” is retained as a place entity.
- Added person-preserving, place-generalizing rewrites for supported social-location associations; extended routine and household-vacancy residual screens.
- Added deterministic subject-reference keys to avoid process-randomized Python hash values.
- Expanded the synthetic research corpus to 78,000 sequences (10,000 normal, 68,000 positive across 34 risk labels), containing 363,808 individual synthetic drafts across 273 template families.
- Retrained the offline TF-IDF baseline on the expanded data. Held-out metrics were micro precision 0.3501, micro recall 0.2195, micro-F1 0.2698 and macro-F1 0.2057; 19 of 34 positive labels had zero recall. The model remains disabled for live inference.
- Added a new 30-case deep-compositional fixture covering subtle professional work, entity type collisions, environmental routines, household/third-party inference, account authorship and recommendation leakage. Total fixed adversarial corpus: 116 fixtures across five JSON datasets.
- Current regression suite: 239 passing tests; branch-aware combined coverage 87.39% (89.46% statement coverage and 82.82% branch coverage).
