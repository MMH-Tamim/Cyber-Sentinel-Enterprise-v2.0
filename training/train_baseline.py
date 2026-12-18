"""Train an optional local TF-IDF multi-label research baseline.

This tool is separate from the live deterministic analyzer. It does not make a
model part of the shipped application or claim that this model is calibrated.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

LABELS = ("none", "location", "exact_address", "contact", "routine", "home_anchor", "work_anchor", "family_context", "child_routine", "travel_absence", "third_party", "cross_post_work", "professional_workflow", "indirect_coordination", "residential_breadcrumbs", "shared_account", "entity_ambiguity", "context_mix", "professional_micro_workflow", "local_area_breadcrumbs", "subject_attribution", "household_environment", "context_time_transition", "entity_role_collisions", 'micro_professional_sequence', 'environmental_commute', 'route_transition', 'dependent_event_coordination', 'spatial_relation_chain', 'functional_venue_aliases', 'third_party_routine', 'multi_role_coordination', 'contextual_entity_disambiguation', 'household_occupancy', 'contextual_authorship_switching')


def load_rows(path: Path) -> tuple[list[str], list[set[str]], list[str], list[str]]:
    texts: list[str] = []
    labels: list[set[str]] = []
    groups: list[str] = []
    templates: list[str] = []
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"sequence_id", "text", "labels", "group_id"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("CSV must contain sequence_id, text, labels and group_id columns; run validate_dataset.py for full checks.")
        for row in reader:
            text = (row.get("text") or "").strip()
            group = (row.get("group_id") or "").strip()
            current = {value.strip() for value in (row.get("labels") or "").split("|") if value.strip()}
            if not text or not group or not current:
                continue
            unknown = current - set(LABELS)
            if unknown:
                raise ValueError(f"Unknown labels: {', '.join(sorted(unknown))}")
            texts.append(text)
            labels.append(current)
            groups.append(group)
            templates.append((row.get("template_id") or "").strip())
    return texts, labels, groups, templates


def train(dataset: Path, output_model: Path, output_metrics: Path) -> dict[str, Any]:
    try:
        import joblib
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import SGDClassifier
        from sklearn.metrics import classification_report, f1_score, precision_score, recall_score
        from sklearn.model_selection import GroupShuffleSplit
        from sklearn.multiclass import OneVsRestClassifier
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import MultiLabelBinarizer
    except ImportError as exc:
        raise SystemExit("Install optional research dependencies with: python -m pip install -e '.[ml]'") from exc

    texts, labels, groups, templates = load_rows(dataset)
    if len(texts) < 100 or len(set(groups)) < 10:
        raise ValueError("Provide at least 100 labeled rows from at least 10 distinct group_id values.")
    label_groups: dict[str, set[str]] = {label: set() for label in LABELS}
    counts = Counter()
    for item, group in zip(labels, groups):
        for label in item:
            counts[label] += 1
            label_groups[label].add(group)
    eligible = [label for label in LABELS if counts[label] >= 20 and len(label_groups[label]) >= 5]
    if len(eligible) < 2:
        raise ValueError("At least two labels must each occur in 20+ rows from 5+ independent groups.")
    filtered = [(text, {label for label in current if label in eligible}, group, template)
                for text, current, group, template in zip(texts, labels, groups, templates)]
    filtered = [row for row in filtered if row[1]]
    texts = [row[0] for row in filtered]
    labels = [row[1] for row in filtered]
    groups = [row[2] for row in filtered]
    templates = [row[3] for row in filtered]

    # Keep connected group/template families together. This prevents an author
    # group or a synthetic wording template from appearing in both partitions.
    parent = list(range(len(texts)))
    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index
    def union(left: int, right: int) -> None:
        left_root, right_root = root(left), root(right)
        if left_root != right_root:
            parent[right_root] = left_root
    first_for_key: dict[tuple[str, str], int] = {}
    for index, (group, template) in enumerate(zip(groups, templates)):
        keys = [("group", group)]
        if template:
            keys.append(("template", template))
        for key in keys:
            if key in first_for_key:
                union(index, first_for_key[key])
            else:
                first_for_key[key] = index
    split_groups = [str(root(index)) for index in range(len(texts))]
    encoder = MultiLabelBinarizer(classes=eligible)
    y = encoder.fit_transform(labels)

    # Search deterministic group splits until each supported label appears in train and test.
    selected = None
    for seed in range(2000):
        splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
        train_idx, test_idx = next(splitter.split(texts, y, split_groups))
        if y[train_idx].sum(axis=0).min() > 0 and y[test_idx].sum(axis=0).min() > 0:
            selected = train_idx, test_idx, seed
            break
    if selected is None:
        raise ValueError("Could not create a group-disjoint split containing every label in both partitions. Add more independent groups or merge rare labels.")
    train_idx, test_idx, split_seed = selected
    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(
            ngram_range=(1, 2), min_df=2, max_features=150_000,
            strip_accents="unicode", sublinear_tf=True, dtype=__import__("numpy").float32,
        )),
        ("classifier", OneVsRestClassifier(SGDClassifier(
            loss="log_loss", alpha=1e-5, max_iter=30, tol=1e-3,
            class_weight="balanced", early_stopping=True,
            validation_fraction=0.1, n_iter_no_change=3,
            random_state=20261211, average=True,
        ), n_jobs=1)),
    ])
    pipeline.fit([texts[i] for i in train_idx], y[train_idx])
    prediction = pipeline.predict([texts[i] for i in test_idx])
    report = classification_report(y[test_idx], prediction, target_names=eligible, output_dict=True, zero_division=0)
    metrics = {
        "product": "Cyber Sentinel Enterprise v2.0", "model_type": "TF-IDF + one-vs-rest SGD logistic classifier (offline research candidate)",
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "rows_after_validation": len(texts), "train_rows": len(train_idx), "test_rows": len(test_idx),
        "train_split_components": len({split_groups[i] for i in train_idx}),
        "test_split_components": len({split_groups[i] for i in test_idx}),
        "train_source_groups": len({groups[i] for i in train_idx}),
        "test_source_groups": len({groups[i] for i in test_idx}),
        "group_overlap": bool({groups[i] for i in train_idx} & {groups[i] for i in test_idx}),
        "template_overlap": bool({templates[i] for i in train_idx if templates[i]} & {templates[i] for i in test_idx if templates[i]}),
        "split_seed": split_seed, "labels": eligible,
        "micro_precision": precision_score(y[test_idx], prediction, average="micro", zero_division=0),
        "micro_recall": recall_score(y[test_idx], prediction, average="micro", zero_division=0),
        "micro_f1": f1_score(y[test_idx], prediction, average="micro", zero_division=0),
        "macro_f1": f1_score(y[test_idx], prediction, average="macro", zero_division=0),
        "per_label": {label: report[label] for label in eligible},
        "created_at_utc": datetime.now(UTC).isoformat(),
        "split_method": "connected-component-disjoint by group_id and optional template_id",
        "test_fraction": 0.25,
        "split_search_attempts": 2000,
        "disclaimer": "Offline multi-post-sequence baseline trained on synthetic examples. Template-family holdout is a stricter synthetic generalization check, but metrics are not real-world accuracy and do not validate the live rule analyzer.",
    }
    output_model.parent.mkdir(parents=True, exist_ok=True)
    output_metrics.parent.mkdir(parents=True, exist_ok=True)
    # joblib/pickle files can execute code when loaded. Only load artifacts you trained or independently trust.
    joblib.dump({"pipeline": pipeline, "labels": eligible, "model_version": "2.0", "inference_enabled": False, "training_scope": "synthetic_sequence_research_only"}, output_model)
    output_metrics.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Train an optional research baseline for Cyber Sentinel Enterprise v2.0.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--model", type=Path, default=Path("models/candidate-v2.0.joblib"))
    parser.add_argument("--metrics", type=Path, default=Path("models/candidate-metrics-v2.0.json"))
    args = parser.parse_args()
    metrics = train(args.dataset, args.model, args.metrics)
    print(json.dumps({key: metrics[key] for key in ("train_rows", "test_rows", "micro_f1", "macro_f1", "group_overlap", "template_overlap")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
