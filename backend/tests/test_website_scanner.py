import io
import zipfile

import pytest
from app.security.url_validator import UnsafeURLError, normalize_public_url
from app.services.website_scanner.accessibility_analyzer import analyze_accessibility
from app.services.website_scanner.performance_analyzer import analyze_performance
from app.services.website_scanner.security_analyzer import analyze_security
from app.services.website_scanner.seo_analyzer import analyze_seo
from app.services.website_scanner.website_crawler import parse_page_html


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://192.168.1.5",
        "http://172.16.0.10",
        "http://metadata.google.internal/computeMetadata/v1/",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "https://user:pass@example.com",
        "https://example.com:8443",
        "http://internal.local",
    ],
)
def test_ssrf_blocks_unsafe_urls(bad_url):
    with pytest.raises(UnsafeURLError):
        normalize_public_url(bad_url)


def test_ssrf_allows_public_https_url():
    assert normalize_public_url("example.com") == "https://example.com/"
    assert normalize_public_url("https://velvety-tartufo-59318e.netlify.app/") == "https://velvety-tartufo-59318e.netlify.app/"


def test_website_scan_endpoint_rejects_localhost_ssrf(client):
    resp = client.post("/api/website/scan", json={"url": "http://127.0.0.1:8000"})
    assert resp.status_code == 400
    assert "prohibited" in resp.json()["detail"].lower() or "internal" in resp.json()["detail"].lower()


def test_website_analyzers_detect_real_issues():
    html = """
    <html>
      <head>
        <script src="/blocking.js"></script>
      </head>
      <body>
        <img src="http://insecure.example.com/pic.png">
        <form><input type="email" name="email"></form>
        <button onclick="doThing()"></button>
        <h1>One</h1>
        <h3>Skipped</h3>
        <div id="dup"></div><div id="dup"></div>
      </body>
    </html>
    """
    parsed = parse_page_html(html, "https://example.com/")

    perf = analyze_performance("https://example.com/", 3500, 200_000, {}, parsed, [])
    assert any("Slow page response" in f["title"] for f in perf)
    assert any("Render-blocking" in f["title"] for f in perf)
    assert any("compression" in f["title"].lower() for f in perf)

    seo = analyze_seo("https://example.com/", parsed, has_robots=False, has_sitemap=False, is_root=True)
    assert any("title" in f["title"].lower() for f in seo)
    assert any("meta description" in f["title"].lower() for f in seo)
    assert any("viewport" in f["title"].lower() for f in seo)
    assert any("robots.txt" in f["title"].lower() for f in seo)
    assert any("sitemap.xml" in f["title"].lower() for f in seo)

    a11y = analyze_accessibility("https://example.com/", parsed)
    assert any("language" in f["title"].lower() for f in a11y)
    assert any("alt" in f["title"].lower() for f in a11y)
    assert any("form field" in f["title"].lower() for f in a11y)
    assert any("button" in f["title"].lower() for f in a11y)
    assert any("heading" in f["title"].lower() for f in a11y)
    assert any("Duplicate" in f["title"] for f in a11y)

    sec = analyze_security("https://example.com/", {"Server": "nginx/1.24.0"}, ["session=abc"], parsed, is_root=True)
    assert any("HSTS" in f["title"] for f in sec)
    assert any("CSP" in f["title"] for f in sec)
    assert any("Mixed content" in f["title"] for f in sec)
    assert any("Cookie" in f["title"] for f in sec)
    assert any("disclosed" in f["title"].lower() for f in sec)


def test_website_history_and_fix_unconfigured(client):
    h = client.get("/api/website/history")
    assert h.status_code == 200
    assert h.json()["total"] == 0

    fix = client.post(
        "/api/website/fix",
        json={"url": "https://example.com", "finding": {"title": "Missing CSP", "severity": "Medium"}},
    )
    assert fix.status_code == 503


def test_project_zip_upload_analyze_validate_download(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("package.json", '{"name":"demo"}')
        zf.writestr("index.html", "<html><body><div>Hi</body></html>")
        zf.writestr("app.py", "def bad():\n    print(undefined_var)\n")
    buf.seek(0)

    up = client.post("/api/project/upload", files={"file": ("site.zip", buf.getvalue(), "application/zip")})
    assert up.status_code == 200
    data = up.json()
    assert data["upload_id"]
    assert len(data["files"]) >= 2

    an = client.post(
        "/api/project/analyze",
        json={"upload_id": data["upload_id"], "files": ["index.html", "app.py"], "include_ai": False},
    )
    assert an.status_code == 200
    assert an.json()["files_analyzed"] == 2

    val = client.post(
        "/api/project/validate",
        json={
            "original_code": "def bad():\n    print(undefined_var)\n",
            "corrected_code": "def bad():\n    print('fixed')\n",
            "filename": "app.py",
        },
    )
    assert val.status_code == 200
    assert val.json()["validation_status"] == "validation_passed"

    dl = client.post(
        "/api/project/download",
        json={"upload_id": data["upload_id"], "patched_files": {"app.py": "def bad():\n    print('fixed')\n"}},
    )
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(dl.content), "r") as zf:
        assert "print('fixed')" in zf.read("app.py").decode("utf-8")
