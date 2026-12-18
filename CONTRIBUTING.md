# Contributing — Cyber Sentinel Enterprise v2.0

Contributions should preserve the exact product identity and v2.0 engine contract. Read `docs/DEVELOPMENT.md`, `docs/THREAT_MODEL.md`, `docs/PRIVACY_AND_DATA_GOVERNANCE.md` and `docs/KNOWN_LIMITATIONS.md` before changing behavior.

Use synthetic or consented examples only. Never commit real posts, addresses, schedules, access tokens, private model artifacts or unlicensed datasets. Every detector change requires positive, hard-negative, variation and adversarial tests with evidence checks. Any new storage, network, telemetry, model-loading or remote deployment behavior requires an explicit privacy/security design update and review.

Run `python scripts/run_release_checks.py` before submitting a change. The strict CI gate must pass. Document known limitations honestly; do not inflate accuracy claims from hand-authored tests or synthetic data.
