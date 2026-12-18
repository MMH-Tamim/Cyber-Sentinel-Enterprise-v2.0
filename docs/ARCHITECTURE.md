# Architecture — Cyber Sentinel Enterprise v2.0

## 1. Purpose and non-goals

Cyber Sentinel Enterprise v2.0 reviews a set of unpublished social-media drafts as one connected sequence. It looks for direct disclosures and plausible inferences that may emerge when places, people, activities, time cues and household context are combined across posts.

The live analysis path is deterministic, local-first and explainable. It does not call a hosted language model, access a social-media account, publish content, geocode places, or retrieve a user's historical posts. A finding is a qualified hypothesis supported by supplied text, not proof that the inferred fact is true.

## 2. High-level pipeline

```text
Browser / CLI / JSON / CSV
          |
          v
Request validation, size limits and normalization
          |
          v
Clause segmentation and context / subject attribution
          |
          v
Feature extraction
  - place and address candidates
  - alias and street-form cues
  - people / relationship references
  - time, date and cadence cues
  - work, study, care, school and activity cues
  - commute, landmark, home and absence cues
          |
          v
Conservative alias resolution and sequence aggregation
          |
          v
Pattern-family detection with evidence provenance
          |
          +--------------------------+
          |                          |
          v                          v
Transparent triage scoring      Evidence graph
          |                          |
          v                          |
Local redaction / review suggestions
          |                          |
          +-------------+------------+
                        v
             Paginated browser/API/CLI report
```

## 3. Core modules

### `cyber_sentinel.normalization`

Validates the accepted post fields, types, identifiers and bounds. It enforces unique post IDs, the configured maximum post count, field length and aggregate character limits. It parses supported ISO-style timestamps without silently guessing an ambiguous format. Empty or malformed optional values produce validation errors or data-quality warnings according to the field contract.

### `cyber_sentinel.context`

Segments text into practical clauses and applies lexical context cues to each segment. It distinguishes author, mixed, collective, third-party, historical, fictional, hypothetical and unknown context where the available wording supports that distinction. It can carry an explicitly named relationship reference, such as `my daughter Emily`, forward within a submitted sequence. It does not perform full syntactic parsing, coreference resolution or identity verification.

A historical or hypothetical phrase in one clause is not intended to suppress unrelated first-person disclosure in another clause. Because the implementation uses deterministic rules, complex quotations, coordinated clauses, sarcasm, ellipsis and ambiguous pronouns can still be misattributed.

### `cyber_sentinel.extractors`

Extracts observable lexical evidence, including:

- Numbered street addresses, common street suffix forms and address-like fragments.
- Email and supported phone-number patterns.
- Capitalized multiword place candidates, cue-led venue descriptions and selected landmark descriptions.
- Common abbreviations, initials and short forms suitable for conservative alias resolution.
- Clock times, weekdays, dates and recurrence expressions.
- Broad work, study, exercise, childcare, school, social and transit-related activity cues.
- Home-area, spatial relationship, landmark, residential vantage, household occupancy and absence cues.
- Person and family/dependent relationship cues.

The extractor records evidence and source post IDs. It does not validate whether a named place exists or determine its real-world coordinates.

### `cyber_sentinel.engines`

Aggregates evidence across distinct posts and emits versioned finding families. Families include direct address/contact disclosure; repeated named or descriptive venues; place/time recurrence; commute and transit patterns; current-home anchors; landmark clusters and residential breadcrumb triangulation; explicit and indirect routines; school/child and family routines; child/caregiver/author schedule coordination; work-like activities across different venue types; household-absence windows; and multi-person temporal linkage.

Alias resolution is intentionally conservative. It supports defined abbreviation/initial/prefix cases and limited candidate comparisons, but it must not merge potentially distinct places merely because their names look similar. Named-person links are similarly constrained to explicit relationship cues in the submitted sequence.

Each finding includes a stable code, qualified inference, category, explanation, subject/context label, severity/priority metadata, confidence label, complete supporting post IDs, bounded evidence excerpts, limitations and precautions. The detector avoids presenting an inferred occupation, home, relationship or schedule as verified fact.

### `cyber_sentinel.scoring`

Produces a deterministic 0–100 screening/triage score from rule weights and evidence. This number is not a probability, calibrated confidence, risk-of-harm estimate or empirical performance metric. Findings and their explanations should be reviewed individually; the aggregate score must not replace them.

### `cyber_sentinel.recommendations`

Creates conservative local generalization suggestions from the extracted evidence. It attempts to generalize recognized names, locations, addresses, weekdays, times, dates, cadence phrases, transit details and relevant contextual clues. Suggestions are checked for recognized residual patterns. When safe removal cannot be established by the deterministic checks, the item is marked `manual_review_required`; it is not represented as guaranteed safe or as an AI-generated paraphrase.

### `cyber_sentinel.analyzer`

Orchestrates normalization, context attribution, extraction, aggregation, scoring, recommendations and graph construction. Complete finding evidence remains available internally for recommendations. API/UI pagination and excerpt display limits do not truncate the underlying supporting-post set. Graph bounds are separate from finding bounds and are accompanied by totals/truncation metadata.

### `app.main` and `app.static`

`app.main` provides the FastAPI routes, Pydantic contracts, JSON/CSV parsing, static-file serving, bounded request body handling, loopback/Host/origin checks and response security headers. The app is designed for one local user and must not be exposed to a LAN or public network.

`app.static` is a dependency-free, same-origin browser interface. User-provided content is rendered through DOM text APIs rather than raw HTML interpolation. It includes a dark/white appearance switch. The selected theme (`dark` or `light`) may be remembered in one browser local-storage key; drafts, evidence, findings and recommendations are not written to that preference key. When browser storage is blocked, the switch remains usable for the current page but the choice may not survive reload.

### `training/` and `models/`

These directories include a 78,000-sequence synthetic multi-post corpus (363,808 draft texts across 273 template/source families), dataset validation, and a trained TF-IDF multi-label research candidate. They are separate from the live analysis path. The candidate is not loaded by the application because group/template-held-out macro-F1 and recall are inadequate. The generated text count exceeds the original 50,000-post volume target, but a consented/licensed real-world corpus remains outstanding.

## 4. Pattern families and confidence discipline

Pattern families are designed around evidence combinations, not a claim that the system understands all natural language. Examples include:

- Repetition of a venue name or a cautiously resolved venue alias.
- Similar commute/transit cues recurring across a sequence.
- A recurring activity or work-like task across different venue categories.
- School/child and indirect care-related clues across clauses or posts.
- Multiple spatial/landmark clues that could narrow a residential area.
- Recurring household-empty/absence descriptions with temporal cues.
- Interacting people, places and times where explicit references link the evidence.

The finding language should use qualified terms such as *possible*, *may suggest* or *could expose*. Evidence provenance must make it possible for the user to inspect the exact posts/clauses that triggered a rule. Do not infer exact addresses, family roles, employment or geographical relationships unsupported by input evidence.

## 5. Data contracts and limits

- Public product identity: `Cyber Sentinel Enterprise v2.0`.
- Package version: `2.0.0`.
- Analysis contract: `2.0`.
- Python support declaration: `>=3.11,<3.15`.
- Maximum sequence: 5,000 posts.
- JSON request body: 12 MiB maximum.
- CSV request body: 25 MiB maximum.
- Maximum aggregate text/metadata: 5,000,000 characters.
- Evidence excerpts: bounded per finding.
- Findings: paginated, with a configured maximum page size.
- Evidence graph: bounded independently and includes truncation information.

The exact field and response schemas are documented in `API_REFERENCE.md` and enforced in code/tests.

## 6. Persistence and data flow

The local web service processes draft content in request memory. It has no application database, account system, server-side draft history, upload directory, telemetry or analytics integration. The current page may hold text and analysis results in memory while open. The browser's local-storage entry is for theme preference only. The CLI writes a report only when the operator supplies an output path.

This does not control operating-system swap, crash dumps, browser extensions, endpoint security/monitoring, backups, shell history, clipboard history or user-created exports.

## 7. Extension and maintenance rules

1. Every new detector requires positive examples, hard negatives and paraphrase/adversarial variants.
2. Findings must preserve post IDs and clause-level evidence provenance.
3. Keep internal evidence complete; bound only presentation layers and explicitly report truncation.
4. Prefer manual review over an unsupported or incomplete rewrite.
5. Avoid global context suppression from a single keyword.
6. Do not automatically merge ambiguous places or people.
7. Keep deterministic application findings separate from optional ML research outputs.
8. Never claim corpus-scale accuracy from a hand-authored regression suite.
9. Any new persistence, network call, model loading, external service or deployment mode requires a documented privacy and security review.


## 7. Typed entities and recommendation safety

The extraction/analyzer path keeps `person`, `place`, `organization`, `address`, `email`, `phone`, `time` and `date` in separate typed buckets. Explicitly identified people are removed from location candidates before the evidence graph and recommendation target set are built. Organizations such as a named company headquarters are distinct from venues and people. Ambiguous names should remain unlinked rather than be forced into a place/person class.

The recommendation pipeline selects targets from the finding codes and per-segment features, chooses a context-matched replacement for the specific draft, then adds distinct alternatives. A residual scanner checks recognized identifiers, temporal cues and finding-family-specific terms. A replacement with a detected residual is marked for manual review. `zero_detected_residuals` means only that the known scanner did not find its monitored cues; it is not a guarantee of zero privacy risk.
