# Dependency inventory — Cyber Sentinel Enterprise v2.0

## Runtime dependencies

| Package | Pin/range | Role | Loaded by live runtime |
|---|---|---|---|
| FastAPI | `0.167.0` | HTTP API and request models | Yes |
| Uvicorn (standard extras) | `0.56.0` | Local ASGI server | Yes, for `serve` |

Python standard-library modules provide CSV/JSON parsing, normalization, regular expressions, hashing, path handling and the analysis logic. There is no database, hosted model API, analytics SDK, remote font, CDN or browser framework dependency.

## Development dependencies

The `dev` extra includes:

- `httpx` for FastAPI client/integration tests.
- `pytest` and `pytest-cov` for regression testing and coverage enforcement.
- `ruff` for linting.

The `security` extra includes:

- `bandit` for Python source scanning.
- `pip-audit` for dependency vulnerability auditing.

The `ml` extra is optional and includes scikit-learn and joblib for the offline TF-IDF/logistic-regression research baseline. Neither package is imported by the live app. The research candidate artifact and metrics are included under `models/` for reproducibility but are not loaded by the live application.

## Version and vulnerability management

The two runtime dependencies are exact-pinned in `pyproject.toml` and `requirements.txt`. Development/research extras use bounded compatible ranges. Release operators should install in a clean environment, run `pip-audit`, review upstream advisories and rebuild with updated tested pins when needed. This source ZIP does not claim that future dependency versions are vulnerability-free.

The project does not ship a universal hash lock for every operating system and optional extra. A deployment requiring bit-for-bit environment reproducibility should generate and retain a platform-specific lock with hashes as part of its own controlled release process. The release archive's `SHA256SUMS.txt` authenticates its source files, not third-party Python wheels.

## Network behavior

At runtime, the application serves the browser UI and API on loopback. It makes no outbound network request for analysis. Package installation, optional security audit and optional research dependency installation require normal package-index access. The browser uses only same-origin requests and local static assets.
