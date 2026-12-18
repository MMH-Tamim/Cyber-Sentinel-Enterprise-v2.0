"""Centralized, auditable limits and product identity for v2.0."""
PRODUCT_NAME = "Cyber Sentinel Enterprise v2.0"
MAX_POSTS = 5_000
MAX_TEXT_CHARS = 10_000
MAX_METADATA_CHARS = 2_000
MAX_TOTAL_CHARS = 5_000_000
MAX_JSON_BYTES = 12 * 1024 * 1024
MAX_CSV_BYTES = 25 * 1024 * 1024
MAX_FINDINGS = 1_000
MAX_EVIDENCE_PER_FINDING = 30
MAX_GRAPH_NODES = 10_000
MAX_GRAPH_EDGES = 25_000
MAX_REWRITES = MAX_POSTS
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
ALLOWED_PORTS = {8000}
STRING_FIELDS = (
    "text", "created_at", "posted_at", "event_at", "place_hint", "media_text",
    "image_text", "image_description", "platform", "source_post_id", "audience_visibility", "edited_from",
)
TEXT_FIELDS = {"text", "media_text", "image_text", "image_description"}
TIMESTAMP_FIELDS = ("created_at", "posted_at", "event_at")
BOOL_FIELDS = ("deleted_previous",)
