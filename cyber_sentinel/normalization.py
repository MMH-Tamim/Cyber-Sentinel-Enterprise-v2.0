"""Strict input normalization, timestamp parsing and bounded input validation."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from .config import BOOL_FIELDS, MAX_METADATA_CHARS, MAX_POSTS, MAX_TEXT_CHARS, MAX_TOTAL_CHARS, STRING_FIELDS, TEXT_FIELDS, TIMESTAMP_FIELDS


def parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def normalize_posts(raw_posts: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    if not isinstance(raw_posts, Sequence) or isinstance(raw_posts, (str, bytes, bytearray)):
        raise ValueError("Posts must be a list of post objects.")
    if not 1 <= len(raw_posts) <= MAX_POSTS:
        raise ValueError(f"Provide between 1 and {MAX_POSTS:,} posts.")
    allowed = set(STRING_FIELDS) | set(BOOL_FIELDS) | {"id"}
    normalized: list[dict[str, Any]] = []
    warnings: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    total_chars = 0
    for index, source in enumerate(raw_posts, 1):
        if not isinstance(source, Mapping):
            raise ValueError(f"Post {index} must be an object.")
        unknown = set(source) - allowed
        if unknown:
            raise ValueError(f"Post {index} contains unsupported fields: {', '.join(sorted(unknown))}.")
        row: dict[str, Any] = {}
        for field in STRING_FIELDS:
            value = source.get(field)
            if value is None:
                text = ""
            elif isinstance(value, bool) or not isinstance(value, (str, int, float)):
                raise ValueError(f"Post {index} field '{field}' must be text.")
            else:
                text = str(value).strip()
            limit = MAX_TEXT_CHARS if field in TEXT_FIELDS else MAX_METADATA_CHARS
            if len(text) > limit:
                raise ValueError(f"Post {index} field '{field}' exceeds {limit:,} characters.")
            row[field] = text
            total_chars += len(text)
        raw_id = source.get("id")
        if raw_id is not None and (isinstance(raw_id, bool) or not isinstance(raw_id, (str, int))):
            raise ValueError(f"Post {index} field 'id' must be text or an integer.")
        post_id = str(raw_id).strip() if raw_id is not None else ""
        post_id = post_id or f"P{index}"
        if len(post_id) > 128:
            raise ValueError(f"Post {index} ID exceeds 128 characters.")
        if post_id in seen_ids:
            raise ValueError(f"Duplicate post ID '{post_id}'. Post IDs must be unique within a review.")
        seen_ids.add(post_id)
        row["id"] = post_id
        for field in BOOL_FIELDS:
            flag = source.get(field, False)
            if flag is None:
                flag = False
            if not isinstance(flag, bool):
                raise ValueError(f"Post {index} field '{field}' must be true or false.")
            row[field] = flag
        row["parsed_timestamps"] = {name: parse_timestamp(row[name]) for name in TIMESTAMP_FIELDS}
        for name in TIMESTAMP_FIELDS:
            if row[name] and row["parsed_timestamps"][name] is None:
                warnings.append({"code": "TIMESTAMP_UNPARSEABLE", "severity": "info", "message": f"Post {post_id}: '{name}' could not be interpreted; temporal reasoning will not use it."})
        # Enforce the aggregate budget before deciding whether a post has analyzable
        # text. Otherwise metadata on skipped rows could bypass the global limit.
        if total_chars > MAX_TOTAL_CHARS:
            raise ValueError(f"Combined text and supplied context exceed {MAX_TOTAL_CHARS:,} characters.")
        if not any(row.get(field) for field in TEXT_FIELDS) and not row.get("place_hint"):
            warnings.append({"code": "EMPTY_POST_SKIPPED", "severity": "info", "message": f"Post {post_id} was skipped because it contains no text or supplied media description."})
            continue
        normalized.append(row)
    if not normalized:
        raise ValueError("No analyzable text was provided. Add text or supplied media context.")
    return normalized, warnings
