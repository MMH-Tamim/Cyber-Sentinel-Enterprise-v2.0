# Threat model — Cyber Sentinel Enterprise v2.0

## Scope and assumptions

This threat model covers the local web application, CLI analysis pipeline, browser UI and optional offline research tooling. The primary use case is a single user reviewing their own drafts on a personal workstation. The software is not designed as a multi-user hosted service.

The application binds to loopback (`127.0.0.1:8000`) and rejects non-loopback clients, unapproved Host values and cross-origin browser requests. It does not provide authentication, user accounts, remote access or isolation from malicious software running under the same operating-system account.

## Assets

| Asset | Sensitivity | Primary concern |
|---|---|---|
| Draft text and supplied media descriptions | High | Private locations, routines, identity and relationships |
| Time and place metadata | High | Home/work anchors, attendance and predictable behavior |
| Analysis findings and rewrites | High | Concentrated summary of sensitive facts |
| Browser state | High | Accidental disclosure through shared devices/extensions |
| CLI reports and exports | High | User-controlled files may persist or be backed up |
| Optional annotated research corpus | Very high | Consent, re-identification, licensing and leakage |
| Model artifacts | Medium/high | Tampering or unsafe deserialization if trusted incorrectly |

## Trust boundaries

1. **Browser to local HTTP server:** all supported routes are intended for loopback use. Origin and Fetch Metadata are checked for browser requests.
2. **JSON/CSV input to application:** untrusted content is validated, bounded and treated as data, never as instructions or executable markup.
3. **Application to browser DOM:** user-provided strings are rendered using text nodes/`textContent`, not raw HTML insertion.
4. **Research dataset to training script:** dataset content is untrusted. The training tool validates schema/labels and separates groups, but dataset rights, consent and label correctness remain the operator's responsibility.
5. **Model artifact to environment:** joblib artifacts use pickle-compatible serialization. Loading an untrusted artifact can execute code. The app does not load any model in v2.0.

## Threats and controls

| Threat | Controls in v2.0 | Residual risk |
|---|---|---|
| Remote client probes local service | Server binds to `127.0.0.1`; middleware checks loopback client IP and Host | A user can change deployment configuration or run a different proxy; security assumptions then change |
| DNS rebinding / hostile Host header | Exact allowlist of loopback Host names and configured local port | Same-machine malicious software is not blocked by loopback controls |
| Cross-origin browser request | Same-origin `Origin` validation, `Sec-Fetch-Site` cross-site rejection, no CORS middleware | Non-browser local processes may omit Origin; this is not an authentication boundary |
| `Origin: null` file-origin page | Null Origin rejected | User should still open the application from its loopback URL, not `file://` |
| Oversized JSON or CSV / chunked request | ASGI request body is bounded even when Content-Length is absent | Resource exhaustion below the configured limit remains possible on constrained systems |
| Malicious post text attempts XSS | Static UI uses text nodes; strict CSP; no inline script or third-party JS | Browser extensions or a compromised local browser are outside app control |
| CSV parser abuse | UTF-8 decoding, known-column allowlist, duplicate-header and row-shape validation, row/size limits | Very large but valid CSV may still consume CPU/memory within the limits |
| Draft retention | No database, upload folder, telemetry or analysis logging in application code | OS swap, crash dumps, browser extensions, backups and manually exported reports may retain data |
| False negative creates unsafe confidence | Explicit limitations, evidence-linked findings, no-finding disclaimer | Detection remains heuristic and can miss unrecognized language or context |
| False positive harms utility | Qualified possible-inference language and visible evidence/limitations | User must decide whether a pattern is relevant |
| Third-party privacy exposure | Subject labels, collateral findings and consent reminders | Subject attribution can be wrong in complex/ambiguous text |
| Research dataset leakage | Group-disjoint split utility and annotation governance requirements | Incorrect `group_id`, unauthorized source material or indirect duplicate leakage can invalidate evaluation |
| Malicious model serialization | No model loading in live app; explicit joblib warning in training docs | Operators may independently load untrusted artifacts in research environments |

## Security headers

The application sets `Cache-Control: no-store`, `Pragma: no-cache`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cross-Origin-Resource-Policy: same-origin`, `Cross-Origin-Opener-Policy: same-origin`, `Referrer-Policy: no-referrer`, a restrictive Permissions Policy and a Content Security Policy limiting scripts, styles and connections to the same origin.

## Non-goals

- Protection against malware, administrator/root access, keyloggers or malicious browser extensions on the same device.
- Secure remote multi-user hosting.
- Encrypted storage, because the application does not intentionally store drafts.
- Automated media forensics, OCR, EXIF stripping, face recognition or geolocation verification.
- A guarantee against stalking, burglary, identity theft or other harm.

## Operational guidance

Keep the default loopback binding. Do not expose the service through a LAN interface, tunnel, reverse proxy or public deployment. Keep Python and dependencies updated. Delete exports securely according to your operating system's capabilities. Do not put real private drafts into public bug reports or test fixtures.

Report security issues privately using the process in `../SECURITY.md`.
