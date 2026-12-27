import io
import zipfile
from unittest.mock import patch

from app.services.ai_base import AIProvider, AIProviderError, AIRateLimitError
from app.services.analysis_service import execute_code_analysis


class _FakeValidAIProvider(AIProvider):
    @property
    def provider_name(self) -> str:
        return "MockGemini"

    @property
    def model_name(self) -> str:
        return "gemini-test-model"

    def is_configured(self) -> bool:
        return True

    def analyze_code(self, code, language, mode, filename="untitled", description=None, question=None, static_findings=None):
        return {
            "summary": "Review completed with one AI finding.",
            "language": language,
            "quality_score": 82,
            "risk_level": "Medium",
            "total_issues": 1,
            "bugs": [],
            "security_issues": [
                {
                    "id": "AI-001",
                    "title": "Potential SQL Injection via f-string",
                    "category": "Security",
                    "severity": "High",
                    "line_number": 2,
                    "description": "Query interpolates user input directly.",
                    "impact": "Attackers may modify SQL statements.",
                    "recommendation": "Use parameterized queries.",
                    "confidence": "High",
                    "verification": "AI identified",
                }
            ],
            "performance_issues": [],
            "quality_issues": [],
            "suggestions": [],
            "corrected_code": "def get_user(cur, uid):\n    return cur.execute('SELECT * FROM users WHERE id = ?', (uid,))\n",
            "change_summary": ["Replaced f-string SQL query with parameterized query."],
        }

    def chat(self, message, code=None, language=None, analysis_summary=None, findings=None, history=None):
        return "Use parameterized queries to prevent SQL injection."


class _FakeFailingAIProvider(AIProvider):
    def __init__(self, exc):
        self._exc = exc

    @property
    def provider_name(self) -> str:
        return "MockGemini"

    @property
    def model_name(self) -> str:
        return "gemini-test-model"

    def is_configured(self) -> bool:
        return True

    def analyze_code(self, *args, **kwargs):
        raise self._exc

    def chat(self, *args, **kwargs):
        raise self._exc


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "Python" in data["supported_languages"]


def test_ai_status_not_configured(client):
    resp = client.get("/api/ai/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["configured"] is False
    assert data["status"] == "not_configured"
    assert "python_ast" in data["static_analyzers_available"]


def test_dashboard_empty_state(client):
    resp = client.get("/api/dashboard/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_analyses"] == 0
    assert data["total_bugs"] == 0
    assert data["average_quality_score"] is None
    assert data["recent_analyses"] == []


def test_empty_code_rejected(client):
    resp = client.post("/api/analyze", json={"code": "   \n  ", "language": "Python"})
    assert resp.status_code == 422


def test_unsupported_language_rejected(client):
    resp = client.post("/api/analyze", json={"code": "println('hi')", "language": "COBOL"})
    assert resp.status_code == 400
    assert "Unsupported" in resp.json()["detail"]


def test_python_static_analysis_without_ai_key(client):
    code = "import os\n\ndef run(cmd):\n    eval(cmd)\n    os.system(cmd)\n"
    resp = client.post(
        "/api/analyze",
        json={"code": code, "language": "Python", "filename": "danger.py", "mode": "security"},
    )
    assert resp.status_code == 200
    body = resp.json()
    result = body["result"]
    assert result["ai_status"] == "not_configured"
    assert result["ai_error"] is not None
    assert len(result["security_issues"]) >= 2
    assert any(s["verification"] == "Confirmed static analysis" for s in result["security_issues"])
    assert result["risk_level"] == "Critical"
    assert body["source_stored"] is False


def test_js_static_pattern_analysis(client):
    code = "function render(el, html) { el.innerHTML = html; eval(html); }\n"
    resp = client.post(
        "/api/analyze",
        json={"code": code, "language": "JavaScript", "filename": "app.js"},
    )
    assert resp.status_code == 200
    sec = resp.json()["result"]["security_issues"]
    assert len(sec) >= 2


def test_ai_provider_response_validation_and_merge():
    code = "def get_user(cur, uid):\n    return cur.execute(f'SELECT * FROM users WHERE id = {uid}')\n"
    result = execute_code_analysis(
        code=code,
        language="Python",
        mode="security",
        provider=_FakeValidAIProvider(),
    )
    assert result.ai_status == "completed"
    assert result.ai_model == "gemini-test-model"
    assert result.corrected_code is not None
    assert any(i.verification == "AI identified" for i in result.security_issues)


def test_ai_provider_failure_does_not_fabricate():
    code = "def add(a, b):\n    return a + b\n"
    result = execute_code_analysis(
        code=code,
        language="Python",
        mode="complete",
        provider=_FakeFailingAIProvider(AIRateLimitError("Rate limit exceeded")),
    )
    assert result.ai_status == "failed"
    assert "Rate limit" in result.ai_error
    assert result.corrected_code is None


def test_ai_provider_generic_error():
    code = "def sub(a, b):\n    return a - b\n"
    result = execute_code_analysis(
        code=code,
        language="Python",
        mode="complete",
        provider=_FakeFailingAIProvider(AIProviderError("Network unreachable")),
    )
    assert result.ai_status == "failed"
    assert "Network unreachable" in result.ai_error


def test_chat_returns_503_when_ai_not_configured(client):
    resp = client.post("/api/chat", json={"message": "Explain this"})
    assert resp.status_code == 503


def test_history_crud_and_source_deletion(client):
    code = "def greet(name):\n    return f'hi {name}'\n"
    create = client.post(
        "/api/analyze",
        json={"code": code, "language": "Python", "filename": "greet.py", "store_source_code": True},
    )
    assert create.status_code == 200
    aid = create.json()["id"]
    assert create.json()["source_stored"] is True

    # Dashboard reflects real record
    stats = client.get("/api/dashboard/stats").json()
    assert stats["total_analyses"] == 1
    assert stats["language_distribution"][0]["name"] == "Python"

    # Detail includes stored source code
    detail = client.get(f"/api/history/{aid}").json()
    assert detail["source_code"] == code

    # Delete stored source code only
    del_src = client.delete(f"/api/history/{aid}/source")
    assert del_src.status_code == 200
    detail_after = client.get(f"/api/history/{aid}").json()
    assert detail_after["source_stored"] is False
    assert detail_after["source_code"] is None

    # Search history
    listed = client.get("/api/history?search=greet").json()
    assert listed["total"] == 1

    # Delete single analysis
    del_one = client.delete(f"/api/history/{aid}")
    assert del_one.status_code == 200
    assert client.get("/api/history").json()["total"] == 0


def test_delete_all_requires_confirm(client):
    resp = client.delete("/api/history")
    assert resp.status_code == 400
    resp_ok = client.delete("/api/history?confirm=true")
    assert resp_ok.status_code == 200


def test_report_exports_json_md_pdf(client):
    code = "def bad(x=[]):\n    eval('1+1')\n    return x\n"
    created = client.post("/api/analyze", json={"code": code, "language": "Python", "filename": "rep.py"}).json()
    aid = created["id"]

    r_json = client.post("/api/reports/json", json={"analysis_id": aid})
    assert r_json.status_code == 200
    assert r_json.json()["filename"] == "rep.py"

    r_md = client.post("/api/reports/markdown", json={"analysis_id": aid})
    assert r_md.status_code == 200
    assert "# CodeGuardian AI" in r_md.text

    r_pdf = client.post("/api/reports/pdf", json={"analysis_id": aid})
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF-")


def test_github_url_validation(client):
    # Invalid arbitrary host
    r1 = client.post("/api/repository/inspect", json={"url": "https://evil.example.com/owner/repo"})
    assert r1.status_code == 400
    # HTTP disallowed
    r2 = client.post("/api/repository/inspect", json={"url": "http://github.com/owner/repo"})
    assert r2.status_code == 400
    # Credentials disallowed
    r3 = client.post("/api/repository/inspect", json={"url": "https://user:pass@github.com/owner/repo"})
    assert r3.status_code == 400


def test_zip_upload_valid_and_analyze(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("src/app.py", "def test():\n    eval('1')\n")
        zf.writestr("README.md", "# ignored")
    buf.seek(0)

    up = client.post("/api/upload/zip", files={"file": ("project.zip", buf.getvalue(), "application/zip")})
    assert up.status_code == 200
    data = up.json()
    assert len(data["files"]) == 1
    assert data["files"][0]["path"] == "src/app.py"
    assert data["skipped_count"] == 1

    an = client.post(
        "/api/upload/zip/analyze",
        json={"upload_id": data["upload_id"], "files": ["src/app.py"], "mode": "security"},
    )
    assert an.status_code == 200
    assert an.json()["files_analyzed"] == 1
    assert an.json()["total_issues"] >= 1


def test_zip_rejects_path_traversal(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../../evil.py", "print('boom')")
    buf.seek(0)

    up = client.post("/api/upload/zip", files={"file": ("bad.zip", buf.getvalue(), "application/zip")})
    assert up.status_code == 400
    assert "unsafe path" in up.json()["detail"].lower()


def test_zip_rejects_symlink(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo("link.py")
        info.create_system = 3  # Unix
        info.external_attr = (0o120777 << 16)
        zf.writestr(info, "/etc/passwd")
    buf.seek(0)

    up = client.post("/api/upload/zip", files={"file": ("sym.zip", buf.getvalue(), "application/zip")})
    assert up.status_code == 400
    assert "symlink" in up.json()["detail"].lower()


def test_single_file_upload(client):
    resp = client.post(
        "/api/upload/file",
        files={"file": ("sample.py", b"print('hello')\n", "text/plain")},
    )
    assert resp.status_code == 200
    assert resp.json()["language"] == "Python"
    assert "hello" in resp.json()["content"]


def test_analyze_endpoint_with_mocked_ai(client):
    with patch("app.services.analysis_service.get_ai_provider", return_value=_FakeValidAIProvider()):
        resp = client.post(
            "/api/analyze",
            json={
                "code": "def get_user(cur, uid):\n    return cur.execute(f'SELECT * FROM users WHERE id={uid}')\n",
                "language": "Python",
                "mode": "security",
            },
        )
    assert resp.status_code == 200
    data = resp.json()["result"]
    assert data["ai_status"] == "completed"
    assert data["corrected_code"] is not None


def test_ai_test_endpoint_returns_503_when_unconfigured(client):
    resp = client.post("/api/ai/test")
    assert resp.status_code == 503


def test_cors_origins_strip_trailing_slashes():
    from app.core.config import Settings

    s = Settings(
        allowed_origins="https://my-app.netlify.app/, http://localhost:5173/ ",
        database_url="postgres://user:pass@host:5432/db",
    )
    assert s.origins_list == ["https://my-app.netlify.app", "http://localhost:5173"]
    assert s.database_url == "postgresql://user:pass@host:5432/db"


def test_dynamic_gemini_model_selection():
    from app.services.gemini_provider import select_best_model

    # Prefers gemini-3.8-flash when available to the API key
    chosen, auto = select_best_model(
        ["models/text-embedding-004", "models/gemini-2.0-flash", "models/gemini-3.8-flash", "models/imagen-3.0"],
        configured_model="",
    )
    assert chosen == "gemini-3.8-flash"
    assert auto is True

    # Falls back cleanly to newest supported flash when stale configured model is missing
    chosen2, auto2 = select_best_model(
        ["models/gemini-2.0-flash", "models/gemini-3.0-flash-preview", "models/embedding-001"],
        configured_model="gemini-2.5-flash",
    )
    assert chosen2 == "gemini-3.0-flash-preview"
    assert auto2 is True

    # Honors explicit configured model when it IS available
    chosen3, auto3 = select_best_model(
        ["models/gemini-2.0-flash", "models/gemini-3.8-flash"],
        configured_model="gemini-2.0-flash",
    )
    assert chosen3 == "gemini-2.0-flash"
    assert auto3 is False


def test_ai_models_endpoint_returns_503_when_unconfigured(client):
    resp = client.get("/api/ai/models")
    assert resp.status_code == 503
