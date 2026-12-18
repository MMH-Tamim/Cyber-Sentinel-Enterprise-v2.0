"""Loopback-only FastAPI application for Cyber Sentinel Enterprise v2.0."""
from __future__ import annotations

import csv
import io
import ipaddress
import json
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from cyber_sentinel import ENGINE_VERSION, __version__
from cyber_sentinel.analyzer import analyze_posts
from cyber_sentinel.config import ALLOWED_HOSTS, ALLOWED_PORTS, MAX_CSV_BYTES, MAX_JSON_BYTES, MAX_POSTS, PRODUCT_NAME

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT / "app"
STATIC_ROOT = APP_ROOT / "static"
DATA_ROOT = APP_ROOT / "data"
CSV_COLUMNS = {
    "id", "text", "created_at", "posted_at", "event_at", "place_hint", "media_text",
    "image_text", "image_description", "platform", "source_post_id", "audience_visibility",
    "edited_from", "deleted_previous",
}

app = FastAPI(title=PRODUCT_NAME, description="Local-first, pre-publication, multi-post privacy review.",
              version=__version__, docs_url=None, redoc_url=None, openapi_url=None)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PostInput(StrictModel):
    id: str | None = Field(default=None, max_length=128)
    text: str = Field(default="", max_length=10_000)
    created_at: str | None = Field(default=None, max_length=2_000)
    posted_at: str | None = Field(default=None, max_length=2_000)
    event_at: str | None = Field(default=None, max_length=2_000)
    place_hint: str | None = Field(default=None, max_length=2_000)
    media_text: str | None = Field(default=None, max_length=10_000)
    image_text: str | None = Field(default=None, max_length=10_000)
    image_description: str | None = Field(default=None, max_length=10_000)
    platform: str | None = Field(default=None, max_length=2_000)
    source_post_id: str | None = Field(default=None, max_length=2_000)
    audience_visibility: str | None = Field(default=None, max_length=2_000)
    edited_from: str | None = Field(default=None, max_length=10_000)
    deleted_previous: bool = False


class AnalyzeRequest(StrictModel):
    posts: list[PostInput] = Field(min_length=1, max_length=MAX_POSTS)


class BodyLimitMiddleware:
    """Buffer bounded request bodies so chunked uploads receive a deterministic 413."""
    def __init__(self, application):
        self.application = application

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.application(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        content_type = headers.get(b"content-type", b"").split(b";", 1)[0].strip().lower()
        limit = MAX_CSV_BYTES if content_type in {b"text/csv", b"application/csv", b"application/octet-stream"} else MAX_JSON_BYTES
        declared = headers.get(b"content-length")
        if declared:
            try:
                size = int(declared)
                if size < 0:
                    await self._reject(send, 400, "Invalid Content-Length header.")
                    return
                if size > limit:
                    await self._reject(send, 413, "Request exceeds the configured upload limit.")
                    return
            except ValueError:
                await self._reject(send, 400, "Invalid Content-Length header.")
                return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > limit:
                await self._reject(send, 413, "Request exceeds the configured upload limit.")
                return
            if not message.get("more_body", False):
                break
        sent = False
        async def replay_receive():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return {"type": "http.disconnect"}
        await self.application(scope, replay_receive, send)

    @staticmethod
    async def _reject(send, status: int, detail: str):
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"),
        ]})
        await send({"type": "http.response.body", "body": body})


class LocalSecurityMiddleware:
    """Enforce loopback client, host and same-origin browser boundaries."""
    def __init__(self, application):
        self.application = application

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.application(scope, receive, send)
            return
        headers = {key.decode("latin1").lower(): value.decode("latin1") for key, value in scope.get("headers", [])}
        try:
            host_parts = urlsplit(f"http://{headers.get('host', '')}")
            host = (host_parts.hostname or "").casefold()
            port = host_parts.port if host_parts.port is not None else 8000
            if host_parts.username or host_parts.password or host_parts.path or host_parts.query or host_parts.fragment:
                raise ValueError("Invalid Host authority")
        except ValueError:
            await self._reject(send, 400, "Invalid Host header.")
            return
        if host not in ALLOWED_HOSTS or port not in ALLOWED_PORTS:
            await self._reject(send, 400, "Cyber Sentinel accepts loopback hostnames and the configured local port only.")
            return
        client = scope.get("client")
        try:
            client_ip = ipaddress.ip_address(client[0]) if client else None
        except ValueError:
            client_ip = None
        # The literal TestClient address is used only in unit tests; production binds to 127.0.0.1.
        if client_ip is None or not client_ip.is_loopback:
            await self._reject(send, 403, "Requests must originate from a loopback client.")
            return
        origin = headers.get("origin")
        if origin:
            try:
                source = urlsplit(origin)
                scheme = scope.get("scheme", "http")
                target_port = port
                source_port = source.port or (443 if source.scheme == "https" else 80)
                valid = (source.scheme == scheme == "http" and (source.hostname or "").casefold() == host
                         and source.hostname in ALLOWED_HOSTS and source_port == target_port
                         and not source.username and not source.password and source.path in {"", "/"}
                         and not source.query and not source.fragment)
            except ValueError:
                valid = False
            if not valid:
                await self._reject(send, 403, "Cross-origin requests are not permitted.")
                return
        if headers.get("sec-fetch-site", "").casefold() == "cross-site":
            await self._reject(send, 403, "Cross-site requests are not permitted.")
            return

        async def secure_send(message):
            if message["type"] == "http.response.start":
                hardening = [
                    (b"cache-control", b"no-store"), (b"pragma", b"no-cache"),
                    (b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
                    (b"cross-origin-resource-policy", b"same-origin"), (b"cross-origin-opener-policy", b"same-origin"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"),
                ]
                existing = {key.lower() for key, _ in message.get("headers", [])}
                message = {**message, "headers": list(message.get("headers", [])) + [(k, v) for k, v in hardening if k not in existing]}
            await send(message)
        await self.application(scope, receive, secure_send)

    @staticmethod
    async def _reject(send, status: int, detail: str):
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send({"type": "http.response.start", "status": status, "headers": [
            (b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(body)).encode("ascii")),
            (b"cache-control", b"no-store"), (b"x-content-type-options", b"nosniff"),
        ]})
        await send({"type": "http.response.body", "body": body})


# Explicit middleware order: security boundary first, then request-size protection.
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(LocalSecurityMiddleware)
app.mount("/static", StaticFiles(directory=STATIC_ROOT, check_dir=True), name="static")


@app.get("/")
def home():
    return FileResponse(STATIC_ROOT / "index.html", media_type="text/html")


@app.get("/api/health")
def health():
    return {"status": "ok", "product": PRODUCT_NAME, "version": __version__, "mode": "local-only"}


@app.get("/api/version")
def version():
    return {"product": PRODUCT_NAME, "version": __version__, "analysis_version": ENGINE_VERSION}


@app.get("/samples/sample_posts.csv")
def sample_posts():
    return FileResponse(DATA_ROOT / "sample_posts.csv", media_type="text/csv", filename="sample_posts.csv")


@app.get("/samples/test_cases.json")
def test_cases():
    return FileResponse(DATA_ROOT / "test_cases.json", media_type="application/json", filename="test_cases.json")


@app.post("/api/analyze")
def analyze(
    payload: AnalyzeRequest,
    findings_offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    findings_limit: Annotated[int, Query(ge=1, le=1000)] = 1000,
    include_recommendations: Annotated[bool, Query()] = True,
):
    try:
        return analyze_posts(
            [item.model_dump(exclude_none=True) for item in payload.posts],
            findings_offset=findings_offset, findings_limit=findings_limit,
            include_recommendations=include_recommendations,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def parse_csv(content: bytes) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.") from exc
    reader = csv.DictReader(io.StringIO(decoded, newline=""))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV must include a header row with a 'text' column.")
    headers = [str(name or "").strip() for name in reader.fieldnames]
    reader.fieldnames = headers
    if len(headers) != len(set(headers)):
        raise HTTPException(status_code=400, detail="CSV contains duplicate column names.")
    unknown = set(headers) - CSV_COLUMNS
    if unknown:
        raise HTTPException(status_code=400, detail=f"CSV contains unsupported columns: {', '.join(sorted(unknown))}.")
    if "text" not in headers and "place_hint" not in headers:
        raise HTTPException(status_code=400, detail="CSV requires a 'text' or 'place_hint' column.")
    rows: list[dict[str, Any]] = []
    warnings: list[dict[str, str]] = []
    for row_number, raw in enumerate(reader, start=2):
        if None in raw:
            raise HTTPException(status_code=400, detail=f"CSV row {row_number} has more fields than the header.")
        item = {key: (value or "").strip() for key, value in raw.items() if key in CSV_COLUMNS}
        bool_value = item.get("deleted_previous", "").casefold()
        if bool_value not in {"", "0", "1", "true", "false", "yes", "no", "y", "n"}:
            raise HTTPException(status_code=400, detail=f"CSV row {row_number} has an invalid deleted_previous value.")
        item["deleted_previous"] = bool_value in {"1", "true", "yes", "y"}
        if any(item.get(field) for field in ("text", "media_text", "image_text", "image_description", "place_hint")):
            rows.append(item)
        else:
            warnings.append({"code": "EMPTY_CSV_ROW_SKIPPED", "severity": "info", "message": f"CSV row {row_number} was empty and skipped."})
        if len(rows) > MAX_POSTS:
            raise HTTPException(status_code=422, detail=f"CSV exceeds the {MAX_POSTS:,}-post limit.")
    if not rows:
        raise HTTPException(status_code=400, detail="CSV contains a header but no analyzable post rows.")
    return rows, warnings


@app.post("/api/analyze-csv")
async def analyze_csv(
    request: Request,
    findings_offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    findings_limit: Annotated[int, Query(ge=1, le=1000)] = 1000,
    include_recommendations: Annotated[bool, Query()] = True,
):
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().casefold()
    if content_type not in {"text/csv", "application/csv", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Send a CSV file using text/csv content type.")
    content = await request.body()
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV uploads must be 25 MiB or smaller.")
    rows, import_warnings = parse_csv(content)
    try:
        result = analyze_posts(
            rows, findings_offset=findings_offset, findings_limit=findings_limit,
            include_recommendations=include_recommendations,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result["import_warnings"] = import_warnings
    result["data_quality_warnings"] = import_warnings + result.get("data_quality_warnings", [])
    return result
