"""Command-line interface for local analysis and loopback web service."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from cyber_sentinel.analyzer import analyze_posts
from cyber_sentinel.config import MAX_CSV_BYTES, MAX_JSON_BYTES, MAX_POSTS, PRODUCT_NAME, STRING_FIELDS


def _read_input(path: Path) -> list[dict[str, Any]]:
    """Read bounded JSON/CSV input and enforce the same basic file contract as the API."""
    if not path.is_file():
        raise ValueError(f"Input file does not exist or is not a regular file: {path}")
    is_csv = path.suffix.casefold() == ".csv"
    size_limit = MAX_CSV_BYTES if is_csv else MAX_JSON_BYTES
    if path.stat().st_size > size_limit:
        raise ValueError(f"Input file exceeds the {size_limit // (1024 * 1024)} MiB limit.")

    if is_csv:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise ValueError("CSV must contain a header row with a 'text' or 'place_hint' column.")
            headers = [str(value or "").strip() for value in reader.fieldnames]
            if len(headers) != len(set(headers)):
                raise ValueError("CSV contains duplicate column names.")
            reader.fieldnames = headers
            allowed = set(STRING_FIELDS) | {"id", "deleted_previous"}
            unknown = set(headers) - allowed
            if unknown:
                raise ValueError(f"CSV contains unsupported columns: {', '.join(sorted(unknown))}.")
            if not ({"text", "place_hint"} & set(headers)):
                raise ValueError("CSV must contain a 'text' or 'place_hint' column.")
            rows: list[dict[str, Any]] = []
            for row_number, raw in enumerate(reader, start=2):
                if None in raw:
                    raise ValueError(f"CSV row {row_number} has more fields than the header.")
                flag = (raw.get("deleted_previous") or "").strip().casefold()
                if flag not in {"", "0", "1", "true", "false", "yes", "no", "y", "n"}:
                    raise ValueError(f"CSV row {row_number} has an invalid deleted_previous value.")
                item = {key: (value or "").strip() for key, value in raw.items() if key in allowed}
                item["deleted_previous"] = flag in {"1", "true", "yes", "y"}
                if any(item.get(field) for field in ("text", "media_text", "image_text", "image_description", "place_hint")):
                    rows.append(item)
                if len(rows) > MAX_POSTS:
                    raise ValueError(f"CSV exceeds the {MAX_POSTS:,}-post limit.")
            return rows

    with path.open("r", encoding="utf-8") as stream:
        payload = json.load(stream)
    if isinstance(payload, dict):
        if "posts" not in payload:
            raise ValueError("JSON object must contain a 'posts' array.")
        payload = payload["posts"]
    if not isinstance(payload, list):
        raise ValueError("JSON input must be a list of post objects or an object containing a 'posts' array.")
    if len(payload) > MAX_POSTS:
        raise ValueError(f"JSON exceeds the {MAX_POSTS:,}-post limit.")
    return payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cyber-sentinel", description=PRODUCT_NAME)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("serve", help="Start the loopback-only local web interface.")
    analyze = sub.add_parser("analyze", help="Analyze a JSON or CSV file and write a JSON report.")
    analyze.add_argument("input", type=Path)
    analyze.add_argument("-o", "--output", type=Path, default=Path("cyber-sentinel-report-v2.0.json"))
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "serve":
            import uvicorn
            uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False, access_log=False)
            return 0
        posts = _read_input(args.input)
        result = analyze_posts(posts, findings_limit=None)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{PRODUCT_NAME}: {result['total_findings_count']} finding(s); score {result['risk_score']}/100 ({result['risk_level']}).")
        print(f"Report written to {args.output.resolve()}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
