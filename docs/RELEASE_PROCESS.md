# Release process — Cyber Sentinel Enterprise v2.0

## Release identity

- Product name: **Cyber Sentinel Enterprise v2.0**.
- Python package version: `2.0.0`.
- Analysis and engine contract version: `2.0`.
- The project folder inside the source ZIP must be exactly `Cyber Sentinel Enterprise v2.0/`.

## Pre-release requirements

1. Work from a clean checkout or freshly extracted source tree.
2. Install Python 3.11–3.14 and the development/security extras.
3. Run the full regression, coverage, compilation, browser JavaScript, lint and security checks.
4. Confirm the FastAPI integration tests request `/`, CSS, JS, favicon, health, JSON analysis, CSV analysis, pagination and chunked oversized requests.
5. Review all unresolved Bandit and pip-audit findings; do not suppress a finding without documenting its rationale.
6. Build the wheel in a clean environment and verify package data includes the UI and sample assets.
7. Build the source archive with `python scripts/build_release.py --strict-checks`.
8. Verify the archive with `python scripts/verify_release.py ../Cyber_Sentinel_Enterprise_v2.0.zip`.
9. Extract the ZIP into a new directory and repeat the documented Windows or POSIX installation smoke test.
10. Publish the ZIP and its outer `.sha256` sidecar together. Keep the internal `SHA256SUMS.txt` with the source archive.

## Build outputs

The standard build creates `Cyber_Sentinel_Enterprise_v2.0.zip` one directory above the project root. The archive contains one top-level directory named exactly `Cyber Sentinel Enterprise v2.0`. The manifest lists each source file except itself and records a SHA-256 digest. The verifier checks ZIP CRC, path safety, required files, product/version and all manifest hashes. The build script also writes an outer checksum sidecar named `<archive>.sha256`.

## Release gate behavior

`python scripts/run_release_checks.py` runs tests with an 80% minimum coverage gate for the live application and analysis core, Python compilation, and browser JavaScript syntax when Node.js is available. Ruff, Bandit and pip-audit are attempted as optional checks. `--strict` makes missing optional tools a failure. CI installs all tools and runs the strict gate.

## Release notes and limitations

Update `CHANGELOG.md` and `docs/VALIDATION_REPORT.md` for each release. A release must not claim a production-ready trained detector, real-world accuracy or calibrated probability unless the corresponding consented/licensed dataset, model, evaluation protocol and measured results are actually included and independently reviewed. The v2.0 archive contains 78,000 synthetic sequences across 273 template/source families with 363,808 generated draft texts (exceeding the 50,000-post volume target only in synthetic volume) and an offline research baseline; it does not contain a consented real-world corpus or an approved live inference model.
