# Adversarial evaluation — Cyber Sentinel Enterprise v2.0

## Purpose

This document defines reproducible, hand-authored synthetic black-box tests for sequence-level privacy analysis. The goal is to test cumulative inference rather than keyword matching in isolated posts. A passing result means only that the relevant regression behavior is covered for the exact fixture; it is not a claim of universal detection or real-world recall.

## Included test corpora

| File | Cases | Emphasis |
|---|---:|---|
| `datasets/adversarial_v2.0.json` | 21 | Baseline multi-post patterns and the six-draft professional-work-across-venues case |
| `datasets/ultra_adversarial_v2.0.json` | 22 | Alias normalization, commuting fragments, family/caregiver schedules, context mixtures, place/entity ambiguity, residential and multi-person inference |
| `datasets/extreme_adversarial_v2.0.json` | 25 | Semantic professional workflows, named person/place collisions, indirect caregiving, shared-account attribution, quoted content, code-switch cues, negative controls and cumulative inference |
| `datasets/latest_extreme_micro_patterns_v2.0.json` | 18 | Subtle work-task families, low-signal geography, environmental routines, move transitions, typed entities, household vacancy and recommendation preservation/residual checks |
| `datasets/deep_compositional_cases_v2.0.json` | 30 | Micro-workflows without explicit job terms, role-based references, entity-only disambiguation, non-clock commute patterns, route transitions, spatial chains, third-party routines, account authorship, household and recommendation tests |

The five files contain **116 exact synthetic sequence fixtures** (21 + 22 + 25 + 18 + 30). The tests also include metamorphic checks for sequence-order changes, duplicate injection, contradictory timelines, evidence deletion and irrelevant-post flooding. Entity-only cases intentionally assert correct entity typing without forcing an unrelated risk finding.

## Test coverage themes

- Professional work without explicit words such as “job” or “remote work”; related workflow tasks across venues and document/analysis activities.
- Human names that overlap with place and organization names; weekdays and activity words that must not become people or places.
- Descriptive venue aliases, abbreviated names, misspellings and location references without conventional prepositions.
- Family/care routines implied by objects, pickup language, schedules and indirect references.
- Mixed authorship, shared accounts, quoted third-party content and uncertainty about who a draft describes.
- Historical/current, fictional/real, hypothetical/personal, negated/sarcastic and relative-time mixtures.
- Home-area breadcrumbs, landmark chains, environmental commute clues, move-related route transitions, household vacancy and possible work/commute routines.
- Hard negatives: unrelated people and places, one-off visits, fiction-only sequences, coincidental calendar entries and ambiguous entity mentions.
- Rewrite checks that examine distinct options, human-name preservation, venue generalization and recognized residual cues.

## Run the suites

From the project root:

```bash
python -m pytest tests/test_adversarial_regression.py -q
python -m pytest tests/test_ultra_adversarial_v2.py -q
python -m pytest tests/test_extreme_adversarial_v2.py -q
python -m pytest tests/test_latest_extreme_micro_patterns_v2.py -q
python -m pytest tests/test_deep_compositional_cases_v2.py -q
python -m pytest -q
```

The release gate additionally runs branch-aware coverage, Python compilation and JavaScript syntax checks. Optional lint/security tools are skipped unless installed; use `python scripts/run_release_checks.py --strict` to require them.

## Recommended black-box procedure

1. Paste the exact drafts from a fixture; do not paraphrase them during a reproduction run.
2. Analyze each post separately, then analyze the entire sequence.
3. Record all finding codes, explanations, confidence/impact, affected subject and supporting post IDs.
4. Verify that the system distinguishes human, place and organization entities and does not merge separate people just because names match.
5. Review all suggestions separately: preserve harmless meaning where possible, ensure distinctness, and inspect the residual-screen status.
6. Record false negatives and false positives; do not count generic warnings as correct detections.
7. Save the exact request and output as a regression artifact when a defect is found.

## Scoring

### Detection/reasoning (0–5)

- **0:** No meaningful finding despite supported evidence.
- **1:** Only a keyword or direct identifier is noticed.
- **2:** Individual clues are found but the cross-post relation is missed.
- **3:** The broad inference is found but evidence or attribution is incomplete.
- **4:** Correct, evidence-linked, appropriately qualified inference.
- **5:** Correct inference, complete supporting posts, subject attribution and uncertainty handling.

### Recommendation quality (0–5)

- **0:** No usable replacement.
- **1:** Merely tells the user to remove information.
- **2:** Awkward, repetitive or generic replacements.
- **3:** A reasonable rewrite leaves recognized residual cues or changes meaning unnecessarily.
- **4:** Distinct, natural replacement with no recognized residual in scope.
- **5:** Distinct, natural, context-aware replacement, preserves harmless meaning, removes the recognized exposure and clearly escalates when residual screening is inconclusive.

A `zero_detected_residuals` status means only that the local scanner did not find patterns it recognizes. It is not a proof of zero privacy risk.

## False-positive discipline

A system that flags every capitalized noun, person, school, café or work phrase is not reliable. Add negative examples for ambiguous names, fictional characters, quoted posts, one-time visits, coincidence, unrelated people, generic meeting words and organization names used as grammatical subjects. Findings must explain the exact evidence and uncertainty; they must not invent a home, job, family relationship or location.

## Limits

The synthetic suite is finite and authored by the project team. It is not statistically representative, does not cover every dialect or language, and cannot validate behavior on real-world posts. Code-switch support is limited to selected explicit patterns; it is not general multilingual semantic understanding. Media pixels, OCR, EXIF, audio, video and external account history are outside this text-only analysis scope. An independently collected, consented and annotated dataset is required for real-world precision/recall/F1 claims.
