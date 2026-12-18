# Research candidate models — Cyber Sentinel Enterprise v2.0

This release includes `candidate-v2.0.joblib` and `candidate-metrics-v2.0.json`. The model is a TF-IDF + one-vs-rest SGD logistic baseline trained offline on 78,000 entirely synthetic multi-post sequences: 10,000 normal and 68,000 positive sequences across 34 privacy-risk labels. The corpus contains 363,808 artificial draft texts across 273 template/source groups.

The candidate was evaluated with a connected group/template-family-disjoint holdout: 58,105 training sequences and 19,895 test sequences, with no group or template overlap. Its measured metrics are micro precision 0.3501, micro recall 0.2195, micro-F1 0.2698 and macro-F1 0.2057. Nineteen of the 34 positive labels had zero recall on this holdout. The candidate is **not approved for live use** and is not loaded by the FastAPI application or CLI. It is included as a transparent research diagnostic, not as an effective production model. The live analysis path remains the deterministic, evidence-linked rule/pattern engine.

Metrics are synthetic benchmark results, not real-world detector accuracy. The corpus is generated from finite template families; strong generalization has not been demonstrated. A consented or licensed, independently annotated real-world dataset and untouched evaluation set are required before model deployment.

**Security:** joblib uses pickle-compatible serialization. Loading an untrusted model file may execute code. Only load artifacts produced by a trusted local training process.
