# Cyber Sentinel Enterprise v2.0

**Local-first, explainable, sequence-aware social-media privacy review.**

Cyber Sentinel Enterprise v2.0 analyzes multiple prepared social-media drafts together before publication. Its purpose is to surface information that can become more revealing when details accumulate across a sequence: recurring places, commute patterns, home-area breadcrumbs, work activity across venues, school/family routines, named-person coordination, household-absence windows and direct identifiers.

The browser application runs on the user's computer and binds to loopback only. Drafts are processed in request memory. The application does not connect to social-media accounts, publish content, send drafts to an external AI service or keep an application-side draft history.

## What is included in v2.0

- FastAPI local application and dependency-free browser interface.
- Dark and white/light appearance modes. The selected theme preference is stored in browser local storage; draft text and analysis results are not written there.
- JSON and CSV analysis with strict schema validation and bounded request sizes.
- Clause-level subject/context attribution for author, mixed, collective, third-party, historical, fictional, hypothetical and unknown clauses.
- Place/entity extraction with conservative alias resolution, street-suffix normalization, short-form initials and unambiguous full-name/prefix linking.
- Sequence-level patterns for recurring named or descriptive venues, transit/commute cues, repeated activity, work tasks across venue types, indirect care routines, school/child context, indirect family routines, current-home anchors, landmark clusters, residential breadcrumb triangulation, household-absence windows, family/caregiver schedule coordination and multi-person temporal linkage.
- Evidence-linked findings with complete internal supporting-post IDs, bounded visible excerpts, finding pagination and an evidence graph with explicit size/truncation metadata.
- Conservative local generalization suggestions. The system marks a draft `manual_review_required` whenever it cannot verify that its recognized sensitive patterns were removed.
- Five fixed black-box adversarial sequence corpora containing 116 exact synthetic fixtures: 21 baseline, 22 ultra-adversarial, 25 extreme, 18 latest micro-pattern/recommendation and 30 deep-compositional cases. Additional tests cover semantic work workflows, person/place/organization collisions, indirect care coordination, code-switch cues, context manipulation, authorship ambiguity and hard-negative controls. Metamorphic checks cover order, duplication, deletion, timeline changes and distractor flooding.
- An included 78,000-sequence synthetic multi-post corpus (10,000 normal and 68,000 positive sequences across 34 risk labels), covering 363,808 individual draft texts, with dataset validation and a trained TF-IDF research candidate. The candidate is deliberately not used by live inference because template-held-out recall and macro-F1 remain insufficient.
- Release tooling, SHA-256 manifest verification, CI configuration, threat model, data-governance guidance, research methodology and end-user/developer documentation.

## What the live analyzer is

The live v2.0 analyzer is a deterministic, explainable rule- and pattern-based system. It aggregates observable lexical/context cues across drafts and reports qualified hypotheses with supporting evidence. It is **not** a trained transformer, neural language model or calibrated probability model. A screening score is a triage value, not a probability of identification or harm.

The release contains a 78,000-sequence entirely synthetic research corpus (363,808 individual synthetic drafts) and an offline TF-IDF candidate. On a connected group/template-family-disjoint synthetic holdout, the candidate achieved 0.2698 micro-F1 and 0.2057 macro-F1; 19 of 34 positive labels had zero recall. It is not enabled in the live application. The original 50,000-individual-post research target is exceeded in synthetic volume only; a consented, independently annotated real-world corpus and empirical model validation remain outstanding. See `docs/RESEARCH_METHODOLOGY.md` and `docs/VALIDATION_REPORT.md`.

## Quick start

### Windows

1. Install Python 3.11, 3.12, 3.13 or 3.14 and the Python Launcher.
2. Extract the release ZIP.
3. Double-click `run_windows.bat`.
4. Open `http://127.0.0.1:8000` in the browser.

The launcher selects an installed supported Python runtime, creates `.venv`, installs the application and starts the local server. Keep the terminal window open while using the app. Press `Ctrl+C` in that window to stop it.

### macOS / Linux

```bash
./run_local.sh
```

Or install manually:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
python -m app.cli serve
```

Open `http://127.0.0.1:8000`. Do not change the bind address to a LAN/public interface or place this single-user app behind a public reverse proxy.

## Browser workflow

1. Paste one draft per paragraph in **Your draft sequence**, or import a CSV file with a `text` or `place_hint` column.
2. Select **Analyze sequence**.
3. Review the screening score, finding descriptions, affected subjects, confidence labels, evidence excerpts, precautions and limitations.
4. Review each suggested generalization. `manual_review_required` means the application refused to present an unverified rewrite as safe.
5. Use finding pagination to inspect the full report and **Export JSON** to retrieve the complete findings/recommendations set.
6. Use **Switch to white mode** / **Switch to dark mode** in the top bar to change appearance.

The app assigns temporary IDs to paste-entered drafts. CSV imports may supply their own IDs.

## CSV contract

Required: `text` or `place_hint`. Supported optional columns:

`id,text,created_at,posted_at,event_at,place_hint,media_text,image_text,image_description,platform,source_post_id,audience_visibility,edited_from,deleted_previous`

`event_at` is used only for optional event-time pattern checks. `created_at` and `posted_at` are not silently substituted for event time. The starter file is `app/data/sample_posts.csv`.

## Command line

```bash
python -m app.cli analyze posts.json --output report.json
python -m app.cli analyze posts.csv --output report.json
```

JSON may be a list of post objects or an object containing a `posts` array. CLI JSON output includes every finding; the evidence graph is still bounded and marks truncation.

## Limits and privacy boundaries

- Maximum 5,000 posts per request.
- Maximum text/image-description field length: 10,000 characters.
- Maximum metadata field length: 2,000 characters.
- Maximum aggregate text/metadata: 5,000,000 characters.
- JSON body limit: 12 MiB; CSV body limit: 25 MiB.
- Findings are paginated at up to 1,000 per API page; each finding displays at most 30 evidence excerpts.
- Evidence graph bounds: 10,000 nodes and 25,000 edges.
- The system does not inspect image pixels, run OCR, extract EXIF, process audio/video, geocode places, access prior social-media posts or know what a follower already knows.

A no-finding result does not prove a sequence is safe. Review the source drafts and recommendations manually. Obtain permission before processing or sharing information about another person.

## Tests and release checks

```bash
python -m pip install -e '.[dev,security]'
python -m pytest --cov=cyber_sentinel --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=80
python -m compileall -q app cyber_sentinel training tests scripts
node --check app/static/js/app.js
ruff check .
```

The five fixed v2.0 adversarial regression corpora are run automatically by pytest and contain 116 exact synthetic sequences (21 + 22 + 25 + 18 + 30). They are a regression set, not a statistically representative evaluation dataset. The deep-compositional corpus includes professional micro-workflows, environmental commute routines, route transitions, spatial breadcrumbs, household coordination, entity collisions, authorship ambiguity and recommendation leakage tests.

Release gate:

```bash
python scripts/run_release_checks.py --strict
python scripts/build_release.py --strict-checks
```

Strict release validation requires the optional lint/security tools to be installed. Review results rather than treating a zero exit code from unit tests as proof of security or semantic completeness.

## Documentation map

- `docs/USER_GUIDE.md` — install, analysis, theme, import/export and safe use.
- `docs/ARCHITECTURE.md` — modules, data flow, attribution and pattern families.
- `docs/API_REFERENCE.md` — endpoints, schema, limits and pagination.
- `docs/ADVERSARIAL_EVALUATION.md` — 116 fixed synthetic adversarial cases across five corpora, plus metamorphic checks and evaluation rules.
- `docs/TESTING_STRATEGY.md` — unit, API, regression, boundary and release test design.
- `docs/KNOWN_LIMITATIONS.md` — what the system cannot reliably determine.
- `docs/THREAT_MODEL.md` — local security boundaries and threat assumptions.
- `docs/PRIVACY_AND_DATA_GOVERNANCE.md` — local data handling and dataset ethics.
- `docs/RESEARCH_METHODOLOGY.md` — synthetic baseline results, combined-data research and the 50,000-individual-post volume target.
- `docs/ANNOTATION_GUIDELINES.md`, `docs/DATASET_CARD_TEMPLATE.md`, `docs/SYNTHETIC_DATASET_CARD.md` — corpus design, annotation and included generated dataset provenance.
- `docs/DEVELOPMENT.md`, `docs/DEPENDENCIES.md`, `docs/RELEASE_PROCESS.md` — engineering workflow.
- `docs/VALIDATION_REPORT.md` — measured checks for this release candidate.
- `datasets/deep_compositional_cases_v2.0.json` — 30 latest deep-compositional detection, entity-disambiguation, recommendation and metamorphic fixtures, run automatically by `tests/test_deep_compositional_cases_v2.py`. `datasets/latest_extreme_micro_patterns_v2.0.json` retains the earlier 18-case regression set.

## Honest research statement

The 116 fixed adversarial sequence fixtures (21 baseline, 22 ultra-adversarial, 25 extreme, 18 latest micro-pattern/recommendation and 30 deep-compositional cases) are synthetic and hand-authored, with additional metamorphic robustness checks. Passing them demonstrates that those specific regressions remain covered; it does not establish general accuracy, precision, recall, F1, general multilingual capability or resistance to every inference strategy. Do not advertise a real-world accuracy percentage without an independently annotated and representative test set.

---


---

## Authors and Contributions

Cyber Sentinel Enterprise v2.0 was jointly researched and
co-developed from planning through implementation, testing,
validation and documentation by two undergraduate students
at Harbin Institute of Technology, Shenzhen (HITSZ).
Both students collaborated across the complete project. The
contribution areas below describe shared work, not separate
or exclusive module ownership.

### Student 1 — SAMIN MOHAMMAD ABDULLAH

**Role:** Co-Researcher & Co-Developer\
**GitHub:** [@AS7X3](https://github.com/AS7X3)

### Student 2 — TAMIM MD MAHAFUJ HASAN

**Role:** Co-Researcher & Co-Developer  
**GitHub:** [@MMH-Tamim](https://github.com/MMH-Tamim)

### Joint Contributions

Both students jointly contributed to:
- Research problem formulation, privacy-risk classification,
  sequence-level analysis design and system architecture.
- Text normalization, contextual and subject attribution,
  place/entity extraction and application integration.
- Cross-post, relational-temporal and deep-pattern detection.
- FastAPI backend, command-line interface and browser-based UI.
- Risk scoring, evidence reporting and privacy-preserving
  recommendation and rewrite-checking mechanisms.
- Synthetic dataset generation, validation, offline ML
  research and research methodology.
- Detection scenario development, adversarial examples,
  hard negatives and regression cases.
- API/integration testing, automated validation, debugging,
  performance evaluation and release engineering.
- Security implementation, threat modeling, privacy review,
  CI configuration and technical documentation.

Both students share work across the entire lifecycle: planning,
implementation, integration, testing, evaluation and
documentation. These are joint contributions, not separate
module assignments or individual ownership claims.

**Contribution Statement:** Both authors co-developed the complete
Cyber Sentinel Enterprise v2.0 project and contributed equally (50% each).

### Project Information

- **Project:** Cyber Sentinel Enterprise v2.0
- **Project Type:** Academic Research & Development Project
- **Academic Level:** Undergraduate
- **Institution:** Harbin Institute of Technology, Shenzhen (HITSZ)
- **License:** MIT
- **Version:** 2.0.0
