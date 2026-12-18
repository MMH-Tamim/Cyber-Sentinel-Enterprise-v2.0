# Development guide — Cyber Sentinel Enterprise v2.0

## Supported environment

- Python 3.11, 3.12, 3.13 or 3.14.
- Node.js is recommended for checking the browser JavaScript bundle.
- Windows, macOS and Linux are supported for local development. The automated CI workflow exercises supported Python versions on Linux and includes a Windows smoke job.

## Setup

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev,security]'
```

Optional research training dependencies are separate:

```bash
python -m pip install -e '.[ml]'
```

They are not required by the live analyzer or local web application.

## Project layout

```text
app/                 FastAPI boundary, CLI, static UI, sample data
cyber_sentinel/      deterministic analysis core
training/            offline dataset validation and optional ML baseline
models/              model-artifact policy and output location
datasets/            annotation template; no private dataset is bundled
docs/                user, architecture, security, privacy and research docs
tests/               unit, adversarial, API and contract tests
scripts/             release checks, packaging, verification and benchmarks
.github/workflows/   continuous integration
```

## Code principles

1. Keep the live runtime local-first and deterministic. Do not introduce remote inference or telemetry without a separately reviewed design and explicit user consent.
2. Preserve the product string and internal engine identifiers at v2.0.0 / v2.0.
3. Findings must cite the post IDs and text excerpts that support them. Heuristic interpretations must be framed as possible inferences, not facts about a person.
4. Attribution and context are segment-level. One historical, hypothetical, fictional or quoted clause must not suppress unrelated clauses in the same post.
5. Keep the complete support set for scoring and recommendations. UI evidence excerpts and graphs may be bounded only when truncation is explicit.
6. Do not let a generated rewrite claim success when a detected pattern remains. Keep the manual-review fallback.
7. Treat all user text as untrusted data. Use DOM text nodes, strict request schemas, bounded inputs and loopback-only deployment.
8. New detection rules require positive, negative, counterexample and adversarial tests.

## Running checks

```bash
python -m pytest -q
python -m pytest --cov=cyber_sentinel --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=80
python -m compileall -q app cyber_sentinel training tests scripts
node --check app/static/js/app.js
ruff check .
bandit -q -r app cyber_sentinel training scripts
pip-audit -r requirements.txt
```

Or run `python scripts/run_release_checks.py`. Use `--strict` to require all lint and security tools. The optional ML training tool is tested for its dataset contracts without claiming model quality when no consented dataset exists.

## Adding a detector

- Add extraction to `cyber_sentinel/extractors.py` only when the signal can be represented with explicit evidence and a bounded value.
- Add a hypothesis in `cyber_sentinel/engines.py` with a stable, uppercase finding code, supporting IDs, evidence excerpts, limitations and impact level.
- Add an intentional score entry in `cyber_sentinel/scoring.py`; scores remain heuristic screening priorities.
- Add conservative redaction in `cyber_sentinel/recommendations.py`. Verify the result against residual patterns and ensure no unsupported rewrite is accepted.
- Add tests covering at least one positive example, one hard negative, one variation, one mixed-context example and one multi-post sequence.
- Update `docs/KNOWN_LIMITATIONS.md`, API docs and this changelog when behavior or contracts change.

## Pull request checklist

- [ ] Tests pass and coverage remains at or above 80% for the live app/core.
- [ ] JavaScript syntax and static asset route tests pass.
- [ ] Security checks pass or documented findings are triaged.
- [ ] No external network, telemetry or storage path was introduced unintentionally.
- [ ] No v3 or other inconsistent product/engine labels were added.
- [ ] User and technical documentation matches the implementation.
- [ ] Sample data contains no real private personal information.
