# Offline sequence-level research training — Cyber Sentinel Enterprise v2.0

This directory contains a reproducible synthetic multi-post sequence generator, a dataset validator and a TF-IDF + one-vs-rest SGD logistic research baseline. These tools are separate from the live deterministic analyzer. The generated model is deliberately **not loaded by the application** because held-out performance is not strong enough for privacy decisions.

## Included synthetic corpus

`datasets/synthetic_training_v2.0.csv` contains **78,000 complete multi-post sequences**: 10,000 normal sequences and 2,000 positive sequences for each of 34 risk labels (68,000 positive sequences). Each row stores multiple drafts separated by a blank line. The sequences contain **363,808 individual synthetic draft texts** in total. The corpus uses 273 source/template groups. It contains artificial templates and names/places/schedules only; it contains no real-user posts or scraped social-media content.

The 34 positive risk labels are `location`, `exact_address`, `contact`, `routine`, `home_anchor`, `work_anchor`, `family_context`, `child_routine`, `travel_absence`, `third_party`, `cross_post_work`, `professional_workflow`, `indirect_coordination`, `residential_breadcrumbs`, `shared_account`, `entity_ambiguity`, `professional_micro_workflow`, `local_area_breadcrumbs`, `subject_attribution`, `household_environment`, `context_time_transition`, `entity_role_collisions`, `context_mix`, `micro_professional_sequence`, `environmental_commute`, `route_transition`, `dependent_event_coordination`, `spatial_relation_chain`, `functional_venue_aliases`, `third_party_routine`, `multi_role_coordination`, `contextual_entity_disambiguation`, `household_occupancy`, `contextual_authorship_switching`, plus the normal `none` class. `group_id` and `template_id` are kept disjoint between train and test partitions.

Run the generator to reproduce the dataset:

```bash
python training/generate_synthetic_corpus.py \
  --output datasets/synthetic_training_v2.0.csv \
  --normal-count 10000 --positive-per-label 2000 --seed 20261211
```

## Validate and train

```bash
python training/validate_dataset.py datasets/synthetic_training_v2.0.csv \
  --target-posts 50000 --output datasets/synthetic_training_report_v2.0.json
python -m pip install -e '.[ml]'
python training/train_baseline.py datasets/synthetic_training_v2.0.csv \
  --model models/candidate-v2.0.joblib \
  --metrics models/candidate-metrics-v2.0.json
```

The trainer creates connected components across `group_id` and optional `template_id`, then uses a deterministic group/template-family-disjoint holdout. It fails rather than silently allowing group/template leakage.

## Candidate result and interpretation

| Metric | Result |
|---|---:|
| Micro precision | 0.3501 |
| Micro recall | 0.2195 |
| Micro F1 | 0.2698 |
| Macro F1 | 0.2057 |

Nineteen of the 34 positive categories have zero recall in this held-out test. Therefore the candidate is **not suitable for live inference** and is not enabled in the web application or CLI. The live analyzer remains the explainable deterministic rule/pattern engine. This is a deliberate quality control: deploying a weak model would risk degrading the current detector.

These metrics measure only this generated corpus and this group/template-disjoint split. They are not evidence of real-world precision, recall, F1, calibration, safety or generalization. A template-generated corpus cannot substitute for an independently annotated, consented holdout. The 363,808 draft count is synthetic volume, not real-user data.

## Preparing real research data

For an external dataset, retain the schema `sequence_id,text,labels,group_id,source_type,consent_basis`; `template_id` and `post_count` are recommended. `text` must contain the full sequence when the label represents cross-post inference. `labels` is a pipe-separated multi-label field. `group_id` should identify an author/session/cohort in a privacy-preserving way. `template_id` should identify a shared template or paraphrase family where known.

The project's initial 50,000-individual-post volume goal is exceeded only in generated synthetic texts. The research requirement for real, consented or licensed and independently annotated data remains open. Never fabricate observations, scrape private posts or assume public visibility grants a research license. See `docs/RESEARCH_METHODOLOGY.md`, `docs/ANNOTATION_GUIDELINES.md` and `docs/PRIVACY_AND_DATA_GOVERNANCE.md`.

**Security warning:** joblib/pickle files can execute code when loaded. Only load artifacts you trained yourself or independently trust. The application intentionally does not load model artifacts.
