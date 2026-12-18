# API reference — Cyber Sentinel Enterprise v2.0

The API is intended for local use. The default server listens on `127.0.0.1:8000`. Interactive API documentation is disabled. Requests must use an allowed loopback Host and originate from a loopback client. Browser requests with an `Origin` header must be same-origin.

## `GET /api/health`

Returns local service status, product name, package version and operating mode.

Example:

```json
{"status":"ok","product":"Cyber Sentinel Enterprise v2.0","version":"2.0.0","mode":"local-only"}
```

## `GET /api/version`

Returns product, package and analysis contract versions.

## `POST /api/analyze`

Content type: `application/json`.

```json
{
  "posts": [
    {"id":"P1","text":"Coffee at Central Perk on 5th."},
    {"id":"P2","text":"Lunch at Central Perk again."}
  ]
}
```

The `posts` field must contain 1–5,000 post objects. Supported keys:

| Field | Type | Maximum | Purpose |
|---|---|---:|---|
| `id` | string/integer | 128 chars | Unique post identifier; generated when omitted |
| `text` | string | 10,000 | Draft text |
| `created_at` | string | 2,000 | Optional traceability metadata |
| `posted_at` | string | 2,000 | Optional traceability metadata |
| `event_at` | string | 2,000 | Optional event-time analysis metadata |
| `place_hint` | string | 2,000 | User-supplied place context |
| `media_text` | string | 10,000 | User-supplied media transcription |
| `image_text` | string | 10,000 | User-supplied image text description/transcription |
| `image_description` | string | 10,000 | User-supplied image description |
| `platform` | string | 2,000 | Optional source/platform label |
| `source_post_id` | string | 2,000 | Optional upstream identifier |
| `audience_visibility` | string | 2,000 | Optional audience context |
| `edited_from` | string | 10,000 | Optional edit provenance |
| `deleted_previous` | boolean | — | Optional marker for prior deletion |

Unknown fields and duplicate IDs are rejected. Combined text/metadata is limited to 5,000,000 characters. A no-content row is skipped with a data-quality warning when other valid rows exist.

### Finding pagination

Query parameters:

- `findings_offset`: integer, default `0`, range `0–100000`.
- `findings_limit`: integer, default `1000`, range `1–1000`.
- `include_recommendations`: boolean, default `true`. Set `false` when retrieving later finding pages; the response keeps the full `recommendation_count` but omits the large rewrite array and sets `recommendations_omitted: true`.

The response includes `total_findings_count`, `findings_count`, `findings_offset`, `findings_limit`, `findings_has_previous`, `findings_has_more` and `findings_truncated`. It also includes `recommendation_count` (the complete count), `recommendations_omitted` and `recommendations`; when the omission option is enabled, the rewrite array is empty but the count remains available. Each recommendation includes `suggested_rewrite`, up to two distinct `alternatives`, typed `redaction_targets`, `rewrite_quality`, `status`, and `post_rewrite_screening`. A `zero_detected_residuals` status means only that the known local scanner found none of its monitored cues; it is not a guarantee of zero real-world privacy risk. The `entity_inventory` separates person, place, organization, address, email, phone, time and date values. Use the same request body and increment the offset by the page size to retrieve the next page. Analysis is recomputed for each page; the service does not persist the submitted drafts.

The browser initially retrieves the complete recommendation set once, then requests later finding pages with `include_recommendations=false` to avoid resending it. The browser JSON export pages through the complete findings list and reassembles unique, stable graph node IDs. The CLI's JSON report is unpaginated. The evidence graph is independently bounded and can still report `truncated: true`.

## `POST /api/analyze-csv`

Content type: `text/csv`, `application/csv` or `application/octet-stream`.

The UTF-8 CSV header must contain `text` or `place_hint`. Duplicate and unknown header names are rejected. Supported columns correspond to the JSON fields above. The body limit is 25 MiB. `deleted_previous` accepts blank, `0`, `1`, `true`, `false`, `yes`, `no`, `y` or `n`.

The same finding pagination and `include_recommendations` parameters apply.

## Static and sample routes

- `GET /` — browser application.
- `GET /static/css/app.css` — stylesheet.
- `GET /static/js/app.js` — browser logic.
- `GET /static/favicon.svg` — icon.
- `GET /samples/sample_posts.csv` — small CSV sample.
- `GET /samples/test_cases.json` — small JSON sample.

## Error behavior

| Status | Meaning |
|---:|---|
| 400 | Invalid Host/CSV format/invalid CSV header |
| 403 | Non-loopback client or cross-origin/cross-site request |
| 413 | JSON or CSV body exceeds its configured limit, including chunked requests |
| 415 | Incorrect content type for CSV endpoint |
| 422 | JSON schema, unknown field, duplicate ID, invalid data or query validation error |

No endpoint publishes content, logs drafts intentionally, or exposes a remote inference API.
