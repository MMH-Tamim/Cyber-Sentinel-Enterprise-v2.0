import json
from fastapi.testclient import TestClient
from app.main import app


def _client():
    return TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 43120))


def test_home_and_all_static_assets_are_served():
    with _client() as client:
        home = client.get("/")
        assert home.status_code == 200
        assert 'Cyber Sentinel Enterprise v2.0' in home.text
        assert '/static/css/app.css' in home.text
        for path in ("/static/css/app.css", "/static/js/app.js", "/static/favicon.svg"):
            response = client.get(path)
            assert response.status_code == 200
            assert len(response.content) > 100


def test_security_headers_are_present_on_html_and_assets():
    with _client() as client:
        response = client.get("/")
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert response.headers["referrer-policy"] == "no-referrer"


def test_health_and_version_use_exact_product_name():
    with _client() as client:
        health = client.get("/api/health").json()
        version = client.get("/api/version").json()
        assert health["product"] == "Cyber Sentinel Enterprise v2.0"
        assert version["product"] == "Cyber Sentinel Enterprise v2.0"
        assert health["version"] == "2.0.0"
        assert version["analysis_version"] == "2.0"


def test_json_analysis_returns_findings_and_recommendations():
    with _client() as client:
        response = client.post("/api/analyze", json={"posts": [
            {"id": "1", "text": "Coffee at Central Perk."},
            {"id": "2", "text": "Lunch at Central Perk again."},
        ]})
        assert response.status_code == 200
        result = response.json()
        assert result["post_count"] == 2
        assert result["total_findings_count"] >= 1
        assert result["recommendation_count"] == 2


def test_extra_json_fields_are_rejected():
    with _client() as client:
        response = client.post("/api/analyze", json={"posts": [{"text": "hi", "private_secret": "x"}]})
        assert response.status_code == 422


def test_empty_posts_are_rejected():
    with _client() as client:
        response = client.post("/api/analyze", json={"posts": []})
        assert response.status_code == 422


def test_duplicate_csv_headers_are_rejected():
    with _client() as client:
        response = client.post("/api/analyze-csv", content="text,text\nA,B\n", headers={"content-type": "text/csv"})
        assert response.status_code == 400
        assert "duplicate" in response.json()["detail"].lower()


def test_csv_unknown_columns_are_rejected():
    with _client() as client:
        response = client.post("/api/analyze-csv", content="text,unexpected\nA,B\n", headers={"content-type": "text/csv"})
        assert response.status_code == 400
        assert "unsupported" in response.json()["detail"].lower()


def test_csv_analysis_runs_end_to_end():
    csv_text = 'id,text\n1,"Coffee at Central Perk."\n2,"Lunch at Central Perk again."\n'
    with _client() as client:
        response = client.post("/api/analyze-csv", content=csv_text, headers={"content-type": "text/csv; charset=utf-8"})
        assert response.status_code == 200
        result = response.json()
        assert result["post_count"] == 2
        assert result["total_findings_count"] >= 1


def test_csv_requires_text_or_place_hint_header():
    with _client() as client:
        response = client.post("/api/analyze-csv", content="id,platform\n1,social\n", headers={"content-type": "text/csv"})
        assert response.status_code == 400
        assert "text" in response.json()["detail"]


def test_csv_rejects_invalid_boolean():
    with _client() as client:
        response = client.post("/api/analyze-csv", content="text,deleted_previous\nhi,maybe\n", headers={"content-type": "text/csv"})
        assert response.status_code == 400


def test_wrong_csv_content_type_is_rejected():
    with _client() as client:
        response = client.post("/api/analyze-csv", content="text\nhello\n", headers={"content-type": "application/json"})
        assert response.status_code == 415


def test_origin_null_is_rejected():
    with _client() as client:
        response = client.post("/api/analyze", json={"posts": [{"text": "Hello"}]}, headers={"Origin": "null"})
        assert response.status_code == 403


def test_cross_origin_is_rejected():
    with _client() as client:
        response = client.post("/api/analyze", json={"posts": [{"text": "Hello"}]}, headers={"Origin": "http://evil.example"})
        assert response.status_code == 403


def test_same_origin_is_accepted():
    with _client() as client:
        response = client.post("/api/analyze", json={"posts": [{"text": "Hello"}]}, headers={"Origin": "http://127.0.0.1:8000"})
        assert response.status_code == 200


def test_cross_site_fetch_metadata_is_rejected():
    with _client() as client:
        response = client.get("/api/health", headers={"Sec-Fetch-Site": "cross-site"})
        assert response.status_code == 403


def test_non_loopback_client_is_rejected():
    with TestClient(app, base_url="http://127.0.0.1:8000", client=("192.0.2.10", 50000)) as client:
        response = client.get("/api/health")
        assert response.status_code == 403


def test_wrong_host_is_rejected():
    with TestClient(app, base_url="http://evil.example:8000", client=("127.0.0.1", 45123)) as client:
        response = client.get("/api/health")
        assert response.status_code == 400


def test_sample_data_routes_work():
    with _client() as client:
        csv_response = client.get("/samples/sample_posts.csv")
        json_response = client.get("/samples/test_cases.json")
        assert csv_response.status_code == 200 and "id,text" in csv_response.text
        assert json_response.status_code == 200
        assert json_response.json()["product"] == "Cyber Sentinel Enterprise v2.0"


def test_chunked_oversized_json_gets_413():
    # A generator body forces a streaming/chunked request without Content-Length.
    def body_chunks():
        remaining = 12 * 1024 * 1024 + 100
        chunk = b"x" * 65536
        while remaining:
            part = chunk[:min(len(chunk), remaining)]
            remaining -= len(part)
            yield part
    with _client() as client:
        response = client.post("/api/analyze", content=body_chunks(), headers={"content-type": "application/json"})
        assert response.status_code == 413


def test_chunked_oversized_csv_gets_413():
    def body_chunks():
        remaining = 25 * 1024 * 1024 + 100
        chunk = b"x" * 65536
        while remaining:
            part = chunk[:min(len(chunk), remaining)]
            remaining -= len(part)
            yield part
    with _client() as client:
        response = client.post("/api/analyze-csv", content=body_chunks(), headers={"content-type": "text/csv"})
        assert response.status_code == 413


def test_api_finding_pagination_contract():
    posts = [{"id": f"A{i}", "text": f"My address is {1000+i} Oak Street."} for i in range(1001)]
    with _client() as client:
        first = client.post("/api/analyze?findings_limit=1000", json={"posts": posts})
        assert first.status_code == 200
        data = first.json()
        assert data["findings_count"] == 1000
        assert data["findings_has_more"] is True
        second = client.post("/api/analyze?findings_offset=1000&findings_limit=1000", json={"posts": posts})
        assert second.status_code == 200
        assert second.json()["findings_has_previous"] is True
        assert second.json()["findings_count"] == data["total_findings_count"] - 1000


def test_api_rejects_unbounded_finding_page_size():
    with _client() as client:
        response = client.post("/api/analyze?findings_limit=5000", json={"posts": [{"text": "Hi"}]})
        assert response.status_code == 422



def test_api_can_omit_recommendation_payload_while_preserving_total():
    with _client() as client:
        response = client.post(
            "/api/analyze?include_recommendations=false",
            json={"posts": [
                {"id": "1", "text": "Coffee at Central Perk."},
                {"id": "2", "text": "Lunch at Central Perk again."},
            ]},
        )
    assert response.status_code == 200
    result = response.json()
    assert result["recommendation_count"] == 2
    assert result["recommendations"] == []
    assert result["recommendations_omitted"] is True


def test_accessible_dark_light_theme_switch_is_bundled_with_local_preference_only():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    html = (root / "app/static/index.html").read_text(encoding="utf-8")
    css = (root / "app/static/css/app.css").read_text(encoding="utf-8")
    js = (root / "app/static/js/app.js").read_text(encoding="utf-8")
    assert 'id="theme-toggle"' in html
    assert 'aria-label="Switch to white mode"' in html
    assert 'Switch to white mode</button>' in html
    assert 'aria-pressed="false"' in html
    assert 'body[data-theme="light"]' in css
    assert 'body[data-theme="dark"]' not in css or ":root" in css
    assert "localStorage.getItem(THEME_STORAGE_KEY)" in js
    assert "localStorage.setItem(THEME_STORAGE_KEY, selected)" in js
    assert "cyber-sentinel-enterprise-v2.0-theme" in js
    # The theme key stores an appearance choice only; drafts are not written to Web Storage.
    assert "localStorage.setItem(\"draft" not in js
    assert "localStorage.setItem(\"posts" not in js
