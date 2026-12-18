import csv
import zipfile

import pytest

from training.train_baseline import load_rows
from training.validate_dataset import LABELS, validate


FIELDNAMES = ["sequence_id", "text", "labels", "group_id", "source_type", "consent_basis", "post_count"]


def _write_dataset(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def _row(sequence_id="S1", text="I visit Central Perk every day.\n\nI return again tomorrow.", labels="location|routine", group_id="G1", source_type="synthetic", consent_basis="synthetic"):
    return {
        "sequence_id": sequence_id,
        "text": text,
        "labels": labels,
        "group_id": group_id,
        "source_type": source_type,
        "consent_basis": consent_basis,
    }


def test_dataset_validator_reports_duplicates_consent_and_target_gaps(tmp_path):
    dataset = tmp_path / "annotated.csv"
    _write_dataset(dataset, [
        _row("S1", consent_basis=""),
        _row("S2", group_id="G2"),
        _row("S3", text="   ", group_id="G3"),
    ])

    report = validate(dataset, target_posts=50_000)

    assert report["rows"] == 3
    assert report["total_posts_in_sequences"] == 4
    assert report["target_reached"] is False
    assert report["unique_groups"] == 2
    assert report["empty_text_rows"] == 1
    assert report["duplicate_normalized_text_rows"] == 1
    assert report["rows_missing_consent_basis"] == 1
    assert report["review_required"] is True
    assert report["label_counts"]["location"] == 2


def test_dataset_validator_rejects_unknown_labels(tmp_path):
    dataset = tmp_path / "bad-label.csv"
    _write_dataset(dataset, [_row(labels="location|made_up_label")])
    with pytest.raises(ValueError, match="unknown labels"):
        validate(dataset)


def test_dataset_validator_requires_group_ids_for_independent_splits(tmp_path):
    dataset = tmp_path / "no-group.csv"
    _write_dataset(dataset, [_row(group_id="")])
    with pytest.raises(ValueError, match="group_id"):
        validate(dataset)


def test_training_loader_rejects_unknown_labels(tmp_path):
    dataset = tmp_path / "train.csv"
    _write_dataset(dataset, [_row(labels="location|not-a-real-label")])
    with pytest.raises(ValueError, match="Unknown labels"):
        load_rows(dataset)


def test_training_loader_returns_text_multilabels_and_groups(tmp_path):
    dataset = tmp_path / "train.csv"
    _write_dataset(dataset, [_row(), _row("S2", "I work at Acme HQ.\n\nI return to the same site.", "work_anchor", "G2")])

    texts, labels, groups, templates = load_rows(dataset)

    assert len(texts) == len(labels) == len(groups) == len(templates) == 2
    assert labels[0] == {"location", "routine"}
    assert labels[1] == {"work_anchor"}
    assert groups == ["G1", "G2"]
    assert templates == ["", ""]
    assert set(LABELS).issuperset(labels[0] | labels[1])


def test_release_verifier_rejects_windows_style_path_traversal(tmp_path):
    from scripts.verify_release import PROJECT_FOLDER, verify

    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(f"{PROJECT_FOLDER}/..\\escape.txt", "not safe")
    with pytest.raises(ValueError, match="Unsafe archive path"):
        verify(str(archive_path))


def test_release_verifier_rejects_duplicate_archive_entries(tmp_path):
    from scripts.verify_release import PROJECT_FOLDER, verify

    archive_path = tmp_path / "duplicate.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(f"{PROJECT_FOLDER}/README.md", "first")
        with pytest.warns(UserWarning, match="Duplicate name"):
            archive.writestr(f"{PROJECT_FOLDER}/README.md", "second")
    with pytest.raises(ValueError, match="Duplicate archive entry"):
        verify(str(archive_path))


def test_synthetic_generator_builds_multi_post_sequences(tmp_path):
    import collections

    from training.generate_synthetic_corpus import LABELS as POSITIVE_LABELS, generate

    output = tmp_path / "synthetic-sequences.csv"
    report = generate(output, normal_count=1000, positive_per_label=100, seed=77)
    with output.open("r", encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))

    assert report["sequences"] == 1000 + 100 * len(POSITIVE_LABELS)
    assert report["normal_sequences"] == 1000
    assert report["positive_sequences"] == 100 * len(POSITIVE_LABELS)
    assert all(row["text"].count("\n\n") >= 2 for row in rows)
    assert all(row["group_id"] == row["template_id"] for row in rows)
    assert all(row["post_count"].isdigit() and int(row["post_count"]) >= 3 for row in rows)
    counts = collections.Counter(row["labels"] for row in rows)
    assert counts["none"] == 1000
    assert all(counts[label] == 100 for label in POSITIVE_LABELS)


def test_dataset_validator_measures_target_in_individual_posts(tmp_path):
    dataset = tmp_path / "post-volume.csv"
    rows = [_row(f"S{i}", text=f"Post A {i}\n\nPost B {i}\n\nPost C {i}", group_id=f"G{i}") for i in range(3)]
    for row in rows:
        row["post_count"] = "3"
    _write_dataset(dataset, rows)
    report = validate(dataset, target_posts=8)
    assert report["total_posts_in_sequences"] == 9
    assert report["target_reached"] is True
    assert report["review_required"] is False
