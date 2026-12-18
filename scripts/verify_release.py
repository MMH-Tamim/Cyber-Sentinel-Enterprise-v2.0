"""Verify the release ZIP structure and every SHA-256 manifest entry."""
from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import PurePosixPath

PROJECT_FOLDER = "Cyber Sentinel Enterprise v2.0"
REQUIRED = {
    "README.md", "VERSION", "pyproject.toml", "LICENSE", "SHA256SUMS.txt",
    "app/main.py", "app/static/index.html", "app/static/css/app.css", "app/static/js/app.js",
    "cyber_sentinel/analyzer.py", "docs/ARCHITECTURE.md", "docs/THREAT_MODEL.md",
    "tests/test_detection_v2.py", "tests/test_api_v2.py",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(path: str) -> tuple[int, int]:
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"ZIP CRC check failed: {bad}")
        names = archive.namelist()
        prefix = PROJECT_FOLDER + "/"
        if not names or any(not name.startswith(prefix) for name in names):
            raise ValueError("Archive entries must all be contained in the exact product folder.")
        files: dict[str, bytes] = {}
        seen_names: set[str] = set()
        for name in names:
            relative = name[len(prefix):]
            if "\\" in relative or ":" in relative:
                raise ValueError(f"Unsafe archive path: {name}")
            pure = PurePosixPath(relative)
            if pure.is_absolute() or ".." in pure.parts or not relative or str(pure) != relative:
                raise ValueError(f"Unsafe archive path: {name}")
            if relative in seen_names:
                raise ValueError(f"Duplicate archive entry: {name}")
            seen_names.add(relative)
            if name.endswith("/"):
                continue
            files[relative] = archive.read(name)
        missing = REQUIRED - set(files)
        if missing:
            raise ValueError(f"Release archive is missing required files: {', '.join(sorted(missing))}")
        lines = files["SHA256SUMS.txt"].decode("utf-8").splitlines()
        manifest_paths: set[str] = set()
        verified = 0
        for line in lines:
            if not line.strip():
                continue
            try:
                expected, relative = line.split("  ", 1)
            except ValueError as exc:
                raise ValueError("Malformed SHA256SUMS.txt entry.") from exc
            if relative in manifest_paths:
                raise ValueError(f"Duplicate manifest entry: {relative}")
            if "\\" in relative or ":" in relative or ".." in PurePosixPath(relative).parts:
                raise ValueError(f"Unsafe manifest path: {relative}")
            if relative not in files or relative == "SHA256SUMS.txt":
                raise ValueError(f"Manifest references missing or invalid file: {relative}")
            if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected.casefold()):
                raise ValueError(f"Malformed SHA-256 digest for: {relative}")
            if digest(files[relative]) != expected.casefold():
                raise ValueError(f"SHA-256 mismatch: {relative}")
            manifest_paths.add(relative)
            verified += 1
        expected_paths = set(files) - {"SHA256SUMS.txt"}
        if manifest_paths != expected_paths:
            missing_manifest = expected_paths - manifest_paths
            unlisted = manifest_paths - expected_paths
            raise ValueError(
                "Manifest does not cover the exact archive contents. "
                f"Unhashed files: {', '.join(sorted(missing_manifest)) or 'none'}; "
                f"invalid entries: {', '.join(sorted(unlisted)) or 'none'}."
            )
        if verified == 0:
            raise ValueError("SHA256SUMS.txt is empty.")
        version = files["VERSION"].decode("utf-8").strip()
        if version != "2.0.0":
            raise ValueError(f"Unexpected software version: {version}")
        return len(files), verified


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a Cyber Sentinel Enterprise v2.0 release archive.")
    parser.add_argument("archive")
    args = parser.parse_args()
    count, checked = verify(args.archive)
    print(f"Archive verified: {count} files, {checked} SHA-256 entries, product folder '{PROJECT_FOLDER}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
