"""Build and verify the source ZIP for Cyber Sentinel Enterprise v2.0."""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT_FOLDER = "Cyber Sentinel Enterprise v2.0"
EXCLUDED_PARTS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".htmlcov", "build", "dist"}
EXCLUDED_FILES = {".coverage", "coverage.xml", "coverage.json"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def included_files() -> list[Path]:
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.name in EXCLUDED_FILES or path.name == "SHA256SUMS.txt":
            continue
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED_PARTS or part.endswith(".egg-info") for part in relative.parts):
            continue
        if path.suffix in {".pyc", ".pyo"}:
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(ROOT).as_posix().casefold())


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Cyber Sentinel Enterprise v2.0 distribution archive.")
    parser.add_argument("--output", type=Path, default=ROOT.parent / "Cyber_Sentinel_Enterprise_v2.0.zip")
    parser.add_argument("--skip-checks", action="store_true", help="Skip tests (not recommended).")
    parser.add_argument("--strict-checks", action="store_true", help="Require lint and security tools.")
    args = parser.parse_args()
    output_resolved = args.output.expanduser().resolve()
    try:
        output_resolved.relative_to(ROOT)
    except ValueError:
        pass
    else:
        print("The release ZIP must be written outside the project source tree.", file=sys.stderr)
        return 2
    args.output = output_resolved
    if not args.skip_checks:
        command = [sys.executable, "scripts/run_release_checks.py"]
        if args.strict_checks:
            command.append("--strict")
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            return result.returncode

    # Build the installable wheel outside the source tree to avoid polluting the ZIP.
    with tempfile.TemporaryDirectory(prefix="cse-v2-wheel-") as wheel_dir:
        result = subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "--wheel-dir", wheel_dir, str(ROOT)], check=False)
        if result.returncode:
            print("Wheel build failed; release archive was not created.", file=sys.stderr)
            return result.returncode

    files = included_files()
    if not files:
        print("No release files were found.", file=sys.stderr)
        return 2
    manifest_path = ROOT / "SHA256SUMS.txt"
    manifest = "\n".join(f"{sha256(path)}  {path.relative_to(ROOT).as_posix()}" for path in files) + "\n"
    manifest_path.write_text(manifest, encoding="utf-8")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp_output = args.output.with_suffix(args.output.suffix + ".tmp")
    try:
        with zipfile.ZipFile(temp_output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in [*included_files(), manifest_path]:
                relative = path.relative_to(ROOT).as_posix()
                archive.write(path, f"{PROJECT_FOLDER}/{relative}")
        verifier = subprocess.run(
            [sys.executable, "scripts/verify_release.py", str(temp_output.resolve())],
            cwd=ROOT,
            check=False,
        )
        if verifier.returncode:
            print("Archive verification failed; existing release output was preserved.", file=sys.stderr)
            return verifier.returncode
        temp_output.replace(args.output)
    finally:
        if temp_output.exists():
            temp_output.unlink()

    digest = sha256(args.output)
    checksum_file = args.output.with_suffix(args.output.suffix + ".sha256")
    checksum_file.write_text(f"{digest}  {args.output.name}\n", encoding="utf-8")
    print(f"Created: {args.output.resolve()}")
    print(f"Files in archive: {len(included_files()) + 1}")
    print(f"SHA-256: {digest}")
    print(f"Checksum file: {checksum_file.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
