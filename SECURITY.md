# Security policy — Cyber Sentinel Enterprise v2.0

## Supported release

Security fixes are tracked against the v2.0.0 source release in this archive.

## Reporting a vulnerability

Do not publish real private drafts, addresses, schedules, credentials or exploit details in a public issue. Contact the project maintainer through the private channel provided by the institution or repository hosting the project. Include the affected version, operating system, Python version, minimal reproduction using synthetic data and expected versus actual behavior. Redact any information that could identify a real person or location.

If no private reporting channel is available, report only a minimal, non-sensitive summary publicly and request a private follow-up channel.

## Scope

In scope: local API security boundary, request parsing and resource limits, XSS/DOM handling, unintended data persistence or network transmission, package/build integrity and unsafe model-loading behavior.

Out of scope: malware or browser-extension compromise on the same machine, operating-system administrator compromise, user-created network exposure, security of external Python package indexes, and privacy risks inherent in drafts the user chooses to export or share.

## Design assumptions

The app is intended to bind to `127.0.0.1:8000`, checks loopback peer addresses, validates the Host and Origin boundary, uses same-origin browser requests, limits request bodies, sets restrictive browser headers and does not persist analysis requests. These controls are not authentication and are not a defense against malicious software already running as the same user.
