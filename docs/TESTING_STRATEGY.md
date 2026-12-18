# Testing strategy — Cyber Sentinel Enterprise v2.0

## 1. Test layers

### Unit tests

Exercise normalization, timestamp parsing, clause segmentation, subject/context attribution, place and alias extraction, activity classification, sequence grouping, scoring, recommendation safety checks, pagination and evidence graph construction.

### Fixed adversarial sequence regression

The black-box corpus comprises five JSON fixtures with 116 exact synthetic sequences: 21 baseline, 22 ultra-adversarial, 25 extreme, 18 latest micro-pattern/recommendation and 30 deep-compositional cases. It includes metamorphic robustness checks for order reversal, exact-duplicate injection, contradictory timelines, evidence deletion and unrelated-post flooding. The suites assert evidence-backed finding families, typed-entity correctness and hard-negative behavior. They cover:

- Same venue expressed as a full name, abbreviation, initials, short form or descriptive phrase.
- Place names appearing without conventional location prepositions.
- Transit/commute clues expressed through times, platforms, buses, drivers and recurring patterns.
- Repeated activities expressed with different work/task language across venue types.
- Indirect childcare, school, family and dependent references.
- Current residence disclosure following historical residence statements.
- Negation, fiction and hypothetical wording mixed with actual first-person disclosures.
- Landmark clusters, spatial breadcrumbs and possible residential triangulation.
- Household absence clues and multi-person temporal coordination.

The test contract checks the expected finding family and evidence linkage. It does not claim that the analyzer has verified the truth of an inferred relationship. New detection changes should add hard negatives to prevent indiscriminate findings.

### Focused regression tests

The suite also retains individual tests for previously identified defects, including:

- Location names without prepositions (`Alder Row 7am bus`).
- Repeated named venues and conservative aliases (`Central Perk`, `CP`, `C.P.`, `Central Pk`, `CPerk`).
- Similar but distinct names (`Central Perk` versus `Central Park`) must not be merged without adequate evidence.
- Mixed author/dependent content and explicitly named person references across drafts.
- Historical plus current address in one post.
- Negated fictional wording and first-person disclosures after hypothetical/fictional context.
- “Before work” language must not automatically turn a café into an employer/workplace.
- Landmark-only wording must not automatically become a commute pattern.
- Every supporting post must have a rewrite candidate or explicit manual-review result, even when evidence excerpts are capped.
- All weekdays in supported schedule patterns must be generalized before a suggestion is presented as complete.
- Image-derived text evidence must be included in the explanation excerpt when supported.
- Unique graph node IDs and valid edge references.
- Pagination, complete result counts and explicit truncation metadata.

### API and security-boundary integration

Verify UI and static asset routes, JSON/CSV parsing, strict schemas, duplicate/unknown columns, content types and error codes, same-origin behavior, Host validation, loopback client enforcement, rejection of `Origin: null`, cross-origin request rejection, response security headers and chunked over-limit body rejection.

### Theme behavior

Verify that the UI provides an accessible dark/white mode toggle, CSS supports both appearances, the JavaScript persists only the selected `light`/`dark` preference, and draft/result content is not stored through the theme preference mechanism. Manual testing should confirm keyboard operation and legibility in both themes.

### Resource-boundary tests

Exercise field lengths, aggregate text/metadata limits, the maximum post count, JSON and CSV byte limits, chunked requests without `Content-Length`, result pagination, evidence excerpt caps and graph node/edge caps.

### Packaging and release verification

Build the wheel and ZIP from a clean tree. Verify ZIP CRCs, product-folder layout, SHA-256 manifest completeness, duplicate members, path traversal rejection and external checksum sidecar. Extract the archive into a fresh directory and rerun tests/asset checks against the extracted copy.

## 2. Browser testing

Automated API tests establish that HTML, CSS, JavaScript and favicon resources are served. Node.js `--check` validates JavaScript syntax. These checks do not simulate a human browser session. Before public distribution, manually test or add Playwright coverage for:

- Paste entry and CSV import.
- Analysis, error handling and empty states.
- Finding pagination and complete JSON export.
- Copy controls and recommendation display.
- Dark/white theme switching, persistence and keyboard accessibility.
- Responsive layout in supported browsers.

## 3. Static and dependency security checks

Run Ruff, Bandit and pip-audit in a controlled environment using the lock/pinned dependency configuration. Review findings rather than suppressing them indiscriminately. Record the tool versions, operating system, Python version, dependency resolution and scan date. A clean automated scan is not a penetration test.

## 4. Test-data governance

- Commit only synthetic examples or data with documented rights and consent.
- Never commit real private posts, private contact details, precise home addresses or authentication data.
- Keep positive examples paired with hard negatives and counterexamples.
- Add spelling, phrasing, context, attribution and formatting variations.
- Measure false positives and false negatives on an independently labeled set; do not use test count as an accuracy metric.
- Keep synthetic regression scores separate from empirical corpus-level evaluation.

## 5. Release thresholds

The configured core coverage threshold is 80% branch-aware coverage for `app` and `cyber_sentinel`. Coverage is not correctness. Every release must also pass the mandatory test suite, compilation, JavaScript syntax, package verification and available CI matrix. Any skipped tool, untested platform or manual browser check must be disclosed in the release validation report.
