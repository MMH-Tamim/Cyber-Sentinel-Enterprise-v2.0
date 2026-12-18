import json
from pathlib import Path

from app.cli import build_parser, _read_input
from cyber_sentinel import ENGINE_VERSION, __version__
from cyber_sentinel.config import PRODUCT_NAME
from cyber_sentinel.normalization import parse_timestamp


def test_version_and_product_contract():
    assert __version__ == "2.0.0"
    assert PRODUCT_NAME == "Cyber Sentinel Enterprise v2.0"
    assert ENGINE_VERSION == "2.0"


def test_parser_has_serve_and_analyze_commands():
    parser = build_parser()
    assert parser.parse_args(["serve"]).command == "serve"
    args = parser.parse_args(["analyze", "example.csv", "--output", "out.json"])
    assert args.input == Path("example.csv")
    assert args.output == Path("out.json")


def test_parse_timestamp_aware_and_invalid():
    assert parse_timestamp("2026-12-11T07:30:00Z").utcoffset().total_seconds() == 0
    assert parse_timestamp("not-a-date") is None


def test_json_file_reader(tmp_path):
    source = tmp_path / "posts.json"
    source.write_text(json.dumps({"posts": [{"text": "Hello"}]}), encoding="utf-8")
    assert _read_input(source) == [{"text": "Hello"}]


def test_csv_file_reader(tmp_path):
    source = tmp_path / "posts.csv"
    source.write_text('id,text,deleted_previous\nA,"Coffee at Central Perk",no\n', encoding="utf-8")
    rows = _read_input(source)
    assert rows[0]["id"] == "A"
    assert rows[0]["deleted_previous"] is False


def test_csv_reader_rejects_duplicate_headers(tmp_path):
    source = tmp_path / "duplicate.csv"
    source.write_text("text,text\none,two\n", encoding="utf-8")
    try:
        _read_input(source)
    except ValueError as exc:
        assert "duplicate" in str(exc).lower()
    else:
        raise AssertionError("duplicate headers must be rejected")


def test_csv_reader_rejects_invalid_boolean_and_unknown_fields(tmp_path):
    source = tmp_path / "bad.csv"
    source.write_text("text,deleted_previous\nHello,perhaps\n", encoding="utf-8")
    try:
        _read_input(source)
    except ValueError as exc:
        assert "invalid deleted_previous" in str(exc)
    else:
        raise AssertionError("invalid boolean values must be rejected")

    source.write_text("text,private_secret\nHello,no\n", encoding="utf-8")
    try:
        _read_input(source)
    except ValueError as exc:
        assert "unsupported columns" in str(exc)
    else:
        raise AssertionError("unknown CSV columns must be rejected")


def test_json_reader_requires_posts_array(tmp_path):
    source = tmp_path / "bad.json"
    source.write_text('{"not_posts": []}', encoding="utf-8")
    try:
        _read_input(source)
    except ValueError as exc:
        assert "posts" in str(exc)
    else:
        raise AssertionError("JSON object without posts should be rejected")


def test_aggregate_character_budget_includes_skipped_metadata_only_posts():
    from cyber_sentinel.normalization import normalize_posts

    posts = [{"id": "VALID", "text": "I visit a place."}]
    posts.extend({"id": f"EMPTY-{index}", "platform": "x" * 2_000} for index in range(2_500))
    try:
        normalize_posts(posts)
    except ValueError as exc:
        assert "Combined text and supplied context" in str(exc)
    else:
        raise AssertionError("metadata on skipped rows must count toward the aggregate input budget")
