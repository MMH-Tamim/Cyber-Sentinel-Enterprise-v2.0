# Validation report — Cyber Sentinel Enterprise v2.0

**Validation date:** 2026-12-11  
**Source version:** `2.0.0`  
**Product identity:** `Cyber Sentinel Enterprise v2.0`

## 1. Scope and interpretation

This report records checks performed against the current source tree in the available Linux environment. It is not a penetration-test certificate, a claim of universal compatibility, proof of perfect natural-language detection, or a guarantee that any post sequence is safe. Synthetic-case passes establish regression coverage only for the exact fixtures and assertions included in this release.

## 2. Executed environment

| Component | Observed local version | Project declaration |
|---|---:|---:|
| Python | 3.13.5 | 3.11–3.14 supported |
| FastAPI | 0.128.2 | 0.167.0 exact pin |
| Uvicorn | 0.48.0 | 0.56.0 exact pin |
| scikit-learn | 1.8.0 | `>=1.5,<2` optional research extra |
| joblib | 1.5.3 | `>=1.4,<2` optional research extra |
| pytest | 9.0.2 | `>=9,<10` |
| pytest-cov | 7.0.0 | `>=6,<8` |
| httpx | 0.28.1 | `>=0.28,<1` |
| Node.js | 22.16.0 | CI uses Node 22 |

**Dependency caveat:** Locally installed FastAPI and Uvicorn do not match the exact runtime pins in `pyproject.toml` and `requirements.txt`. Runtime behavior has therefore not been verified against the exact pinned production pair in this environment. Run the configured CI matrix with the exact locked dependencies before broad publication.

## 3. Automated results

| Check | Result | Detail |
|---|---:|---|
| Full regression suite | **239 passed** | Unit, API, contract, CLI, theme, typed-entity, recommendation, research-tool and adversarial robustness tests |
| Branch-aware combined coverage | **87.39%** | 1,664/1,860 statements and 699/844 branch outcomes covered; exceeds the configured 80% gate |
| Statement coverage | **89.46%** | `coverage.py` statement coverage |
| Branch coverage | **82.82%** | `coverage.py` branch coverage |
| Fixed adversarial sequence fixtures | **116/116 in the fixture suite** | Five JSON corpora described below; exact fixture regression only |
| Deep-compositional test module | **40 tests passed** | Professional micro-workflows, indirect routines, entity collisions, recommendation safety and robustness controls |
| Previously missed six-post mobile-work sequence | **Passed** | All six drafts support `ACTIVITY_ACROSS_MULTIPLE_VENUES`; post-specific rewrites are asserted |
| Person/place/organization typing | **Passed in covered fixtures** | Human names, named venues, organizations, role references and weekday exclusions are tested separately |
| Recommendation regression | **Passed in covered fixtures** | Distinct options, person-name preservation, location generalization and residual scanner behavior |
| Python bytecode compilation | **Passed** | `app`, `cyber_sentinel`, `training`, `tests` and `scripts` |
| Browser JavaScript syntax | **Passed** | Node.js `--check` |
| Static asset/API integration | **Passed** | Browser CSS, JavaScript and favicon routes are covered by API tests |
| Theme contract | **Passed** | Dark/light selector and CSS appearance-mode contract are tested |
| Local security boundary | **Passed in automated tests** | Loopback/Host, same-origin, `Origin: null`, cross-origin and security-header cases |
| Request-size handling | **Passed in automated tests** | Chunked oversized JSON/CSV requests return HTTP 413 |
| Pagination/evidence integrity | **Passed in automated tests** | Complete counts, supporting IDs, stable graph references and explicit truncation metadata |
| Release verifier tests | **Passed** | Duplicate ZIP entries and traversal-style member paths are rejected |

Coverage command:

```bash
python -m pytest --cov=cyber_sentinel --cov=app --cov-branch \
  --cov-report=term-missing --cov-fail-under=80 -q
```

## 4. Black-box evaluation inventory

Five hand-authored synthetic corpora contain **116 exact fixtures**:

| File | Cases | Emphasis |
|---|---:|---|
| `datasets/adversarial_v2.0.json` | 21 | Baseline sequence patterns and multi-venue professional activity |
| `datasets/ultra_adversarial_v2.0.json` | 22 | Aliases, commuting fragments, family/caregiver schedules, context and entity ambiguity |
| `datasets/extreme_adversarial_v2.0.json` | 25 | Semantic work, entity collisions, third-party and shared-account attribution, context manipulation and negative controls |
| `datasets/latest_extreme_micro_patterns_v2.0.json` | 18 | Low-signal professional activity, residential breadcrumbs, route transitions and recommendation checks |
| `datasets/deep_compositional_cases_v2.0.json` | 30 | Professional workflows without explicit job terms, entity-type collisions, environmental commute patterns, route transitions, dependent/multi-role coordination, spatial chains, third-party routines, authorship ambiguity, rewrite leakage and metamorphic cases |

The deep-compositional fixture includes entity-only cases that are expected to produce correct typed entities without forcing a privacy finding. This is deliberate: entity recognition and risk inference are separate tasks. The suite also includes hard negatives and metamorphic tests for sequence order, duplicate injection, distractor flooding, contradictory timelines and evidence deletion.

Passing these fixtures does not establish a general detection rate. The test cases are authored by the project team and are not a representative sample of actual public or private social-media posts.

## 5. Synthetic sequence corpus

`datasets/synthetic_training_v2.0.csv` contains:

| Measure | Count |
|---|---:|
| Complete multi-post sequences | **78,000** |
| Normal sequences | **10,000** |
| Positive sequences | **68,000** |
| Positive risk labels | **34 categories, 2,000 sequences each** |
| Template families / independent groups | **273** |
| Individual draft texts inside sequences | **363,808** |
| Duplicate normalized sequence texts | **0** |
| Empty-text or invalid-post-count rows | **0** |
| Missing synthetic provenance markers | **0** |

The validator report is `datasets/synthetic_training_report_v2.0.json`. The original 50,000-individual-post target is exceeded in **synthetic generated text volume only**. The corpus is wholly synthetic, generated from finite hand-authored templates and controlled substitutions. It is not a real-user dataset and does not establish natural-language representativeness or real-world detector accuracy.

## 6. Offline research model candidate

A TF-IDF + one-vs-rest SGD logistic candidate is stored in `models/candidate-v2.0.joblib`; metrics are in `models/candidate-metrics-v2.0.json`. Evaluation used a connected group/template-family-disjoint holdout with 58,105 training sequences and 19,895 test sequences; no group or template overlap was observed.

| Metric | Result |
|---|---:|
| Micro precision | **0.3501** |
| Micro recall | **0.2195** |
| Micro F1 | **0.2698** |
| Macro F1 | **0.2057** |
| Positive labels with zero recall | **19 of 34** |

The candidate is **not approved for live inference** and is not loaded by the browser application or CLI. The live analyzer remains a deterministic, explainable, evidence-linked rule/pattern engine. Keeping this weak candidate offline is intentional; enabling it would risk degrading detection. These metrics apply only to the synthetic holdout, not real-world data.

## 7. Local performance benchmark

The included benchmark script was run locally with three repetitions per input size. Median end-to-end analysis times were:

| Drafts in one request | Median time |
|---:|---:|
| 100 | 67.54 ms |
| 1,000 | 555.82 ms |
| 5,000 | 3,115.82 ms |

The benchmark includes the analysis/recommendation path used by the script. These measurements are illustrative results from one Linux/Python environment, not a service-level objective or cross-platform performance guarantee.

## 8. Security and packaging caveats

The automated suite exercises local-only request boundaries, same-origin rules, input handling and ZIP validation. It is not an independent penetration test, dependency security review or security certification. Ruff, Bandit and pip-audit were unavailable in the build environment and were not run; their results must not be described as passing. The exact pinned FastAPI/Uvicorn environment, native Windows GUI startup and manual browser accessibility still require platform CI/manual verification.

Observed packaging verification for this build:

- Python wheel `cyber_sentinel_enterprise-2.0.0-py3-none-any.whl` built successfully (95,745 bytes).
- ZIP archive contained 81 members under the single required root folder `Cyber Sentinel Enterprise v2.0/`.
- The internal `SHA256SUMS.txt` covered the 80 non-manifest files; the release verifier accepted every digest and rejected no paths.
- ZIP CRC validation returned no bad member.
- The archive was extracted into a new directory; **239 tests passed** from the extracted copy, and Python compilation plus Node.js JavaScript syntax checks passed.
- The external `.sha256` sidecar matched the built ZIP digest.

The verification above applies to the archive produced from the source tree associated with this report. Rebuild and reverify after any source or documentation change.

## 9. Remaining work before broad publication

- Run strict CI with exact pinned runtime, development and security dependencies.
- Execute Ruff, Bandit and pip-audit and review all findings.
- Verify installation/start/stop flows on supported Windows, macOS and Linux systems.
- Perform manual browser visual/accessibility checks in current Chrome and Edge.
- Build a lawful, consented/licensed and independently double-annotated real-world corpus; preserve source provenance and group-disjoint partitions.
- Evaluate precision, recall, F1, calibration and false-negative/false-positive costs on an untouched real-world holdout before enabling any ML candidate.
- Arrange an independent security review before any network-exposed or multi-user deployment.
