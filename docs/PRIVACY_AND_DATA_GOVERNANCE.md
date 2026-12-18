# Privacy and data governance — Cyber Sentinel Enterprise v2.0

## Application data handling

### Data entered by the user

The application accepts draft text, optional media transcriptions/descriptions, location hints, timestamps and other optional traceability metadata. All are treated as potentially sensitive.

### Runtime behavior

- Analysis is performed locally in the application process.
- The application contains no outbound AI/API integration, social-media account connector, analytics SDK or telemetry client.
- The application has no database or user account system.
- JSON/CSV request bodies are processed in memory and are not intentionally written to an upload directory.
- The web interface keeps the current text and result in page memory. It does not write drafts to browser localStorage or sessionStorage.
- The CLI writes a report only when the operator explicitly runs a command with an output path.

This describes application behavior, not a promise that the workstation leaves no trace. Operating-system swap, crash dumps, endpoint monitoring, backups, browser extensions, clipboard managers, shell history and user-created exports may retain information.

## Data minimization recommendations

1. Analyze only the posts needed for the review.
2. Omit timestamps, platform names, account identifiers and media descriptions unless they improve the review.
3. Replace real names with temporary labels when identity is not essential to the test.
4. Avoid submitting third-party private data without authority or consent.
5. Do not include real personal data in public tests, screenshots, bug reports or documentation.
6. Delete exported reports and source files when no longer required.

## Third-party information

A draft can reveal information about a child, relative, friend, colleague or another person. The application may surface collateral disclosure separately, but its attribution is heuristic. The user remains responsible for permissions, consent, minimization and the consequences of publication.

## Research dataset governance

The optional training tooling is not bundled with a corpus. The intended 50,000-post research target must be assembled only from sources for which collection and research use are permitted. Acceptable source categories may include:

- Explicitly consented participant submissions collected under an approved protocol.
- Publicly licensed or otherwise lawfully reusable text with documented provenance and purpose limitations.
- Synthetic examples created for controlled coverage of linguistic patterns, clearly marked as synthetic and never counted as real-user evidence.

Do not scrape private accounts, bypass platform access controls, republish private messages, or infer consent from public visibility alone. Review platform terms, copyright, privacy, data-protection and institutional ethics requirements before collection.

## Dataset controls

- Store raw source data separately from code and release archives.
- Record source, license/consent basis, collection date, intended use, retention period and removal process.
- Remove direct identifiers where they are not required for annotation.
- Keep `group_id` privacy-preserving and stable enough to prevent author/session leakage across data splits.
- Restrict access to raw text and annotation exports.
- Publish dataset statistics and documentation rather than raw posts unless rights expressly permit publication.
- Provide a process for withdrawal or removal when the collection basis requires it.

## Retention

The application does not define a retention period because it does not maintain a server-side repository. Research data custodians must define retention and deletion schedules before collection. Exported reports are controlled by the user or researcher who creates them.
