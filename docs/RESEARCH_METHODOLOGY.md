# Research methodology — Cyber Sentinel Enterprise v2.0

## 1. Research problem

A single social-media post may reveal little by itself, while a sequence of drafts can expose routines, recurring venues, home/work associations, family relationships or behavioral patterns. The research objective is to identify plausible inferences a viewer could make from multiple posts considered together and provide traceable mitigation suggestions before publication.

## 2. Current implementation boundary

The shipped application is a deterministic, explainable sequence reasoner. It uses clause-level context and subject heuristics, typed entity extraction, work/activity and location pattern grouping, transparent heuristic scoring and locally screened, context-matched rewrites. It is not a trained neural model, and it does not load the optional candidate model.

This release also includes a fully synthetic sequence corpus and a trained TF-IDF + one-vs-rest SGD logistic research candidate. The model is deliberately kept out of live inference because its held-out recall is weak and synthetic data cannot establish real-world generalization. It is a reproducible research artifact, not a production AI model.

## 3. Included synthetic corpus and combined-data acquisition plan

The release includes `datasets/synthetic_training_v2.0.csv`: **78,000 synthetic multi-post sequences**, made up of 10,000 normal sequences and 2,000 positive sequences in each of 34 risk categories (68,000 positive sequences). Each row holds multiple drafts separated by a blank line; the corpus contains **363,808 individual synthetic draft texts**. The examples use artificial names, venues, schedules, contacts and other placeholders. They are not scraped or user-supplied. The generator uses 273 template/source families and keeps group/template families disjoint across train and test partitions. The accompanying validation report records counts, label distribution, duplicates and synthetic provenance fields.

The initial research volume target was **50,000 individual posts**. The current synthetic corpus exceeds that count in generated draft texts, but the broader combined-data research objective still requires lawful, consented/licensed and independently annotated data; synthetic volume does not satisfy that evidentiary requirement. The intended approach should combine several independently governed source types rather than rely on one source:

1. **Consented participant submissions:** posts or draft-like examples collected under a documented consent protocol. This source is useful for naturally occurring language but requires heightened privacy controls.
2. **Lawfully reusable public/licensed text:** material whose license and collection terms permit the intended research use. Public availability alone is not sufficient evidence of permission.
3. **Controlled synthetic examples:** hand-authored scenarios, counterexamples and paraphrase variants designed to cover rare patterns, ambiguous context, negation, mixed authorship, temporal clues and adversarial wording. Synthetic records must be labeled as synthetic and reported separately.

The final corpus report must state exact source counts, source-specific restrictions, collection dates, deduplication, excluded records and label distribution. If a source type cannot be obtained lawfully, replace it with a consented or synthetic collection and document the change; do not silently scrape a substitute. The included synthetic corpus contains more than 50,000 generated draft texts but is not a real-world corpus and must not be represented as natural social-media language or as a substitute for consented/licensed data.

## 4. Proposed label taxonomy

Sequence-level classes in the optional baseline are the normal class `none` plus 34 positive labels: `location`, `exact_address`, `contact`, `routine`, `home_anchor`, `work_anchor`, `family_context`, `child_routine`, `travel_absence`, `third_party`, `cross_post_work`, `professional_workflow`, `indirect_coordination`, `residential_breadcrumbs`, `shared_account`, `entity_ambiguity`, `context_mix`, `professional_micro_workflow`, `local_area_breadcrumbs`, `subject_attribution`, `household_environment`, `context_time_transition` and `entity_role_collisions`.

The current generated file assigns one primary label per sequence for this baseline experiment. A future human-annotated corpus should support multi-label cases when multiple independent risk families occur together. Subject/context attribution (author, third party, collective, historical, fictional, hypothetical and unknown) must be recorded separately from disclosure labels.

A single post may have multiple labels. Sequence-level labels and inference-level annotations should be maintained separately from post-level labels so that cross-post findings are not incorrectly attributed to one isolated post.

## 5. Annotation protocol

1. Create an annotation handbook with positive, negative, borderline and adversarial examples for every label.
2. Annotate author, third-party, collective, historical, fictional, hypothetical and unknown context separately from disclosure categories.
3. Record evidence spans and the inference rationale; do not label a conclusion without citing text that supports it.
4. Use two independent annotators for a pilot and a defined adjudication process.
5. Measure inter-annotator agreement per label (for example, Cohen's kappa for binary labels or an appropriate multi-label agreement method) and revise ambiguous definitions before scaling.
6. Preserve source provenance and consent/license basis in the data-governance record.
7. Keep a separate set of hard negatives, including names that look similar but are distinct places, quoted content, negated contexts and historical/current mixtures.

See `ANNOTATION_GUIDELINES.md`.

## 6. Data quality and splits

- Deduplicate exact and normalized near-duplicate text before splitting.
- Keep posts from the same author/session/source group in only one partition.
- Prefer group-disjoint 70/15/15 train/validation/test partitions for model selection and a final untouched holdout.
- Do not split by random individual row when posts from one participant or source may be correlated.
- Report source composition and label distributions for every partition.
- Ensure rare classes have enough independent groups; if not, report the limitation rather than overstate results.

The provided training script forms connected split components from both `group_id` and optional `template_id`, then uses a group-disjoint train/test split. In the included synthetic corpus, template family and synthetic cohort are deliberately aligned, so phrase families are held out together. The script fails when supported labels cannot be represented in both partitions. A dissertation-grade study should reserve a validation set and a final untouched test set before tuning.

## 7. Evaluation plan

For the optional ML baseline, report:

- Per-label precision, recall, F1 and support.
- Micro/macro precision, recall and F1.
- Exact-match/subset accuracy where meaningful.
- False-negative review for high-impact categories such as exact address, child routine and home absence.
- False-positive review for similar venue names, quoted text, historical statements and hypothetical examples.
- Error analysis by source type, language variety, text length and context category where ethically appropriate and adequately sampled.
- Calibration/threshold analysis before any probability-like display.

For the deterministic product, maintain a gold regression set and report per-scenario detection coverage and false-positive/false-negative examples. Do not call rule-based scenario pass rates “precision” unless a defined representative labeled evaluation set supports that metric.

## 8. Baselines and ablations

Suggested comparisons:

- Single-post detector versus sequence-level aggregation.
- Exact location matching versus normalized alias handling.
- Whole-post attribution versus clause-level attribution.
- Rules-only versus optional TF-IDF model-assisted candidate labels.
- Redaction with and without residual-pattern checks.

Ablation claims require controlled datasets and fixed evaluation splits.

## 9. Ethical and privacy safeguards

The research must not create an operational surveillance dataset. Use data minimization, consent, purpose limitation, controlled access, documented retention and a removal process. Do not publish raw private posts. Avoid using sensitive traits as model features unless a valid ethics protocol expressly justifies the research question and safeguards.

## 10. Current evidence and limitations

The included optional baseline was trained on the 78,000 synthetic sequences using a connected group/template-disjoint holdout (58,105 training sequences and 19,895 test sequences; zero group/template overlap). The recorded metrics are micro precision 0.3501, micro recall 0.2195, micro F1 0.2698 and macro F1 0.2057. Nineteen of the 34 positive labels have zero recall on the held-out test. This candidate is therefore **not approved for live inference**; the web app and CLI do not load it. The low recall is an explicit reason to avoid deploying it as a detector. The current live engine remains deterministic and rule-based.

The synthetic set and hand-authored adversarial regressions are software-development resources, not a representative empirical benchmark. No real-world accuracy, precision, recall, F1, calibrated probability or universal pattern-detection claim is made for v2.0. The 50,000-individual-post synthetic volume threshold is exceeded by generated examples, but the separate combined-data goal still requires lawful consented/licensed material and an independently annotated real-world evaluation set.
