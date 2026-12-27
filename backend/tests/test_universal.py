from unittest.mock import patch

import pytest
from app.services.ai_base import AIProvider


class _MockFixAIProvider(AIProvider):
    @property
    def provider_name(self) -> str:
        return "MockGemini"

    @property
    def model_name(self) -> str:
        return "gemini-test"

    def is_configured(self) -> bool:
        return True

    def analyze_code(self, *args, **kwargs):
        return {
            "summary": "Fixed undefined variable.",
            "language": "Python",
            "quality_score": 95,
            "risk_level": "Minimal",
            "total_issues": 0,
            "syntax_errors": [],
            "bugs": [],
            "security_issues": [],
            "performance_issues": [],
            "quality_issues": [],
            "suggestions": [],
        }

    def generate_fix(self, code, language, issues, instructions=None):
        return {
            "corrected_code": "def add(a, b):\n    result = a + b\n    print(result)\n\nadd(10, 20)\n",
            "change_summary": ["Replaced undefined 'reslt' with 'result'."],
        }

    def chat(self, *args, **kwargs):
        return "ok"


@pytest.mark.parametrize(
    "expected_lang,snippet",
    [
        ("Python", "def add(a, b):\n    result = a + b\n    print(result)\n"),
        ("Python", 'num=5\nprint("nu")\n'),
        ("Java", 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hi");\n    }\n}\n'),
        ("C", '#include <stdio.h>\nint main(void) {\n    printf("Hi\\n");\n    return 0;\n}\n'),
        ("C++", '#include <iostream>\n#include <vector>\nint main() {\n    std::cout << "Hi" << std::endl;\n    return 0;\n}\n'),
        ("JavaScript", 'const greet = (name) => {\n    console.log("Hello " + name);\n};\n'),
        ("TypeScript", "interface User {\n    id: number;\n    name: string;\n}\nconst u: User = { id: 1, name: 'A' };\n"),
        ("HTML", "<!DOCTYPE html>\n<html><head><title>Hi</title></head><body><h1>Hello</h1></body></html>\n"),
        ("CSS", "body {\n    display: flex;\n    background-color: #0b1120;\n    font-size: 16px;\n}\n"),
        ("PHP", "<?php\n$name = $_GET['name'];\necho $name;\n?>\n"),
        ("Go", 'package main\nimport "fmt"\nfunc main() {\n    fmt.Println("hi")\n}\n'),
        ("Rust", 'fn main() {\n    let mut x = 5;\n    println!("{}", x);\n}\n'),
        ("Kotlin", 'data class User(val name: String)\nfun main() {\n    println("hi")\n}\n'),
        ("Swift", 'import Foundation\nfunc greet() -> String {\n    guard let x = Optional("hi") else { return "" }\n    return x\n}\n'),
        ("C#", 'using System;\nnamespace App {\n    class Program {\n        static void Main(string[] args) {\n            Console.WriteLine("Hi");\n        }\n    }\n}\n'),
        ("Ruby", "class Greeter\n  def hi(name)\n    puts name\n  end\nend\n"),
        ("SQL", "SELECT id, name FROM users WHERE active = 1 ORDER BY name;\n"),
        ("Dart", "import 'package:flutter/material.dart';\nclass App extends StatelessWidget {\n  Widget build(context) => Text('hi');\n}\n"),
        ("Shell", '#!/bin/bash\nif [ -f "$1" ]; then\n    echo "exists"\nfi\n'),
        ("JSON", '{\n  "name": "codeguardian",\n  "version": 1\n}\n'),
        ("YAML", "---\nservice: codeguardian\nports:\n  - 8000\n  - 5173\n"),
        ("XML", '<?xml version="1.0"?>\n<config><env>prod</env></config>\n'),
        ("JSX", "import React from 'react';\nexport function Card() {\n  return (<div className=\"box\">Hello</div>);\n}\n"),
        ("TSX", "import React, { useState } from 'react';\ninterface CardProps { title: string; }\nexport const Card: React.FC<CardProps> = ({ title }) => {\n  const [open] = useState<boolean>(false);\n  return <div className=\"box\">{title}</div>;\n};\n"),
        ("Vue", '<template><div>{{ msg }}</div></template>\n<script setup lang="ts">\nconst msg = "hi";\n</script>\n<style>.x { color: red; }</style>\n'),
        ("SCSS", "$primary: #3b82f6;\n@mixin flex { display: flex; }\n.btn { @include flex; &:hover { color: $primary; } }\n"),
        ("Angular TypeScript", "import { Component } from '@angular/core';\n@Component({ selector: 'app-root', template: '<h1>Hi</h1>' })\nexport class AppComponent {}\n"),
        ("Bash", '#!/bin/bash\nlocal name="world"\nif [[ -n "$name" ]]; then\n  echo "$name"\nfi\n'),
        ("PowerShell", '$items = Get-ChildItem -Path "."\nWrite-Host $items\n'),
        ("R", 'library(ggplot2)\ndf <- data.frame(x = c(1, 2, 3))\n'),
        ("Scala", 'object Main {\n  def main(args: Array[String]): Unit = {\n    println("Hello")\n  }\n}\n'),
        ("Perl", 'use strict;\nuse warnings;\nmy $x = 1;\nprint "$x\\n";\n'),
        ("Lua", 'local function greet(name)\n  print(name)\nend\n'),
        ("MATLAB", 'x = linspace(0, 10, 50);\ndisp(x);\n'),
    ],
)
def test_auto_detect_all_25_languages(client, expected_lang, snippet):
    resp = client.post("/api/detect-language", json={"code": snippet})
    assert resp.status_code == 200
    data = resp.json()
    assert data["recognized"] is True
    assert data["language"] == expected_lang, f"Expected {expected_lang}, got {data['language']} ({data})"
    assert data["confidence"] >= 40


def test_unknown_language_plain_prose(client):
    resp = client.post(
        "/api/detect-language",
        json={"code": "Hello this is just a normal English sentence with no code inside it at all."},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["recognized"] is False
    assert data["display_name"] == "Language Not Recognized"


def test_extension_conflict_detected(client):
    resp = client.post(
        "/api/detect-language",
        json={
            "filename": "Main.java",
            "code": "def add(a, b):\n    return a + b\n\nif __name__ == '__main__':\n    print(add(1, 2))\n",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "Python"
    assert data["extension_conflict"] is True
    assert "java" in data["conflict_message"].lower()


def test_mixed_language_html_js_css(client):
    snippet = "<!DOCTYPE html><html><head><style>body{color:red;}</style></head><body><script>console.log(1);</script></body></html>"
    resp = client.post("/api/detect-language", json={"code": snippet})
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "HTML"
    assert "JavaScript" in data["mixed_languages"]
    assert "CSS" in data["mixed_languages"]


def test_mixed_language_php_html(client):
    snippet = "<!DOCTYPE html><html><body><?php echo 'hi'; ?></body></html>"
    resp = client.post("/api/detect-language", json={"code": snippet})
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "PHP"
    assert "HTML" in data["mixed_languages"]


def test_auto_analyze_without_manual_language_python_errors(client):
    # Undefined variable (Ruff F821) — no language field supplied!
    code = "def add(a, b):\n    result = a + b\n    print(reslt)\n\nadd(10, 20)\n"
    resp = client.post("/api/analyze", json={"code": code})
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "Python"
    assert data["result"]["detection"]["recognized"] is True
    all_issues = data["result"]["bugs"] + data["result"]["syntax_errors"]
    assert any("reslt" in i["description"].lower() or "reslt" in i["title"].lower() for i in all_issues)


def test_python_syntax_and_indentation_errors(client):
    bad_syntax = "def foo(\n    return 1\n"
    r1 = client.post("/api/analyze/static", json={"code": bad_syntax})
    assert r1.status_code == 200
    assert len(r1.json()["result"]["syntax_errors"]) >= 1

    bad_indent = "def foo():\nprint('oops')\n"
    r2 = client.post("/api/analyze/static", json={"code": bad_indent})
    assert r2.status_code == 200
    assert len(r2.json()["result"]["syntax_errors"]) >= 1


def test_java_missing_semicolon_static(client):
    code = 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hi")\n    }\n}\n'
    resp = client.post("/api/analyze/static", json={"code": code})
    assert resp.status_code == 200
    assert resp.json()["language"] == "Java"
    assert len(resp.json()["result"]["syntax_errors"]) >= 1


def test_c_missing_semicolon_and_gets(client):
    code = '#include <stdio.h>\nint main(void) {\n    char buf[10];\n    gets(buf);\n    printf("hi")\n    return 0;\n}\n'
    resp = client.post("/api/analyze/static", json={"code": code})
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["language"] == "C"
    assert len(res["security_issues"]) >= 1
    assert len(res["syntax_errors"]) >= 1


def test_js_syntax_error_via_node_check(client):
    code = "const x = 1;\nfunction broken( { console.log(x); }\n"
    resp = client.post("/api/analyze/static", json={"code": code})
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["language"] == "JavaScript"
    assert len(res["syntax_errors"]) >= 1


def test_html_and_css_and_json_and_yaml_and_xml_errors(client):
    html = "<html><body><div><img src='a.png'></body></html>"
    rh = client.post("/api/analyze/static", json={"code": html})
    assert rh.status_code == 200
    assert rh.json()["language"] == "HTML"
    assert len(rh.json()["result"]["syntax_errors"]) >= 1

    css = "body {\n    color: red\n    display: block;\n}\n"
    rc = client.post("/api/analyze/static", json={"code": css})
    assert rc.status_code == 200
    assert rc.json()["language"] == "CSS"
    assert len(rc.json()["result"]["syntax_errors"]) >= 1

    bad_json = '{\n  "a": 1,\n}\n'
    rj = client.post("/api/analyze/static", json={"code": bad_json, "filename": "data.json"})
    assert rj.status_code == 200
    assert rj.json()["language"] == "JSON"
    assert len(rj.json()["result"]["syntax_errors"]) >= 1

    bad_yaml = "service: api\n  bad: indent: here\n"
    ry = client.post("/api/analyze/static", json={"code": bad_yaml, "filename": "cfg.yml"})
    assert ry.status_code == 200
    assert ry.json()["language"] == "YAML"
    assert len(ry.json()["result"]["syntax_errors"]) >= 1

    bad_xml = "<?xml version='1.0'?><root><child></root>"
    rx = client.post("/api/analyze/static", json={"code": bad_xml, "filename": "doc.xml"})
    assert rx.status_code == 200
    assert rx.json()["language"] == "XML"
    assert len(rx.json()["result"]["syntax_errors"]) >= 1


def test_analyze_ai_returns_503_when_unconfigured(client):
    resp = client.post("/api/analyze/ai", json={"code": "print(1)\n"})
    assert resp.status_code == 503


def test_fix_endpoint_honest_unconfigured_and_mocked(client):
    code = "def add(a, b):\n    result = a + b\n    print(reslt)\n"
    r_unconf = client.post("/api/fix", json={"code": code})
    assert r_unconf.status_code == 200
    assert r_unconf.json()["ai_status"] == "not_configured"
    assert r_unconf.json()["corrected_code"] is None

    with patch("app.api.routes_analyze.get_ai_provider", return_value=_MockFixAIProvider()):
        r_mock = client.post("/api/fix", json={"code": code})
    assert r_mock.status_code == 200
    body = r_mock.json()
    assert body["ai_status"] == "completed"
    assert "print(result)" in body["corrected_code"]
    assert body["validation_status"] in {"improved", "no_static_issues", "no_change", "regressed"}


def test_verify_fix_detects_improvement(client):
    orig = "def add(a, b):\n    result = a + b\n    print(reslt)\n\nadd(10, 20)\n"
    fixed = "def add(a, b):\n    result = a + b\n    print(result)\n\nadd(10, 20)\n"
    resp = client.post(
        "/api/verify-fix",
        json={"original_code": orig, "corrected_code": fixed, "use_ai": False},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["issues_before"] >= 1
    assert data["issues_after"] == 0
    assert len(data["fixed_issues"]) >= 1
    assert data["status"] == "improved"


def test_upload_alias_auto_detects_content(client):
    resp = client.post(
        "/api/upload",
        files={"file": ("script.txt", b"def hello():\n    print('hi')\n", "text/plain")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "Python"
    assert data["detection"]["recognized"] is True


def test_python_multiple_undefined_names_exact_location(client):
    code = 'num = 5\nprint(nu)\nprit("Hello")\n'
    resp = client.post("/api/analyze/static", json={"code": code, "filename": "demo.py"})
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["language"] == "Python"
    bugs = res["bugs"]
    assert len(bugs) == 2
    by_line = {b["line_number"]: b for b in bugs}
    assert 2 in by_line and 3 in by_line
    assert "nu" in by_line[2]["description"]
    assert by_line[2]["column_number"] == 7
    assert by_line[2]["code_snippet"] == "print(nu)"
    assert by_line[2]["file_path"] == "demo.py"
    assert "prit" in by_line[3]["description"]
    assert by_line[3]["column_number"] == 1
    assert by_line[3]["code_snippet"] == 'prit("Hello")'


def test_valid_python_has_zero_errors(client):
    code = 'num = 5\nprint(num)\nprint("Hello")\n'
    resp = client.post("/api/analyze/static", json={"code": code})
    assert resp.status_code == 200
    res = resp.json()["result"]
    assert res["syntax_errors"] == []
    assert res["bugs"] == []


def test_multi_language_cpp_and_typescript_static(client):
    cpp = '#include <iostream>\nint main() {\n    std::cout << "hi"\n    return 0;\n}\n'
    r_cpp = client.post("/api/analyze/static", json={"code": cpp})
    assert r_cpp.status_code == 200
    assert r_cpp.json()["language"] == "C++"
    assert len(r_cpp.json()["result"]["syntax_errors"]) >= 1

    ts = "interface User { id: number; }\nfunction render(el: HTMLElement, h: string) { el.innerHTML = h; }\n"
    r_ts = client.post("/api/analyze/static", json={"code": ts})
    assert r_ts.status_code == 200
    assert r_ts.json()["language"] == "TypeScript"
    assert len(r_ts.json()["result"]["security_issues"]) >= 1


def test_exact_7_prompt_snippets_detection_and_errors(client):
    # 1. Python
    r_py = client.post("/api/analyze/static", json={"code": "num = 5\nprint(nu)\n"})
    assert r_py.json()["language"] == "Python"
    assert any("nu" in b["description"] for b in r_py.json()["result"]["bugs"])

    # 2. JavaScript (undefined y inside console.log)
    r_js = client.post("/api/analyze/static", json={"code": "const x = 10;\nconsole.log(y);\n"})
    assert r_js.json()["language"] == "JavaScript"
    assert any("y" in b["title"] for b in r_js.json()["result"]["bugs"])

    # 3. Java (missing semicolon)
    r_java = client.post("/api/analyze/static", json={"code": 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello")\n    }\n}\n'})
    assert r_java.json()["language"] == "Java"
    assert len(r_java.json()["result"]["syntax_errors"]) >= 1

    # 4. C (missing semicolon)
    r_c = client.post("/api/analyze/static", json={"code": '#include <stdio.h>\nint main() {\n    printf("Hello")\n    return 0;\n}\n'})
    assert r_c.json()["language"] == "C"
    assert len(r_c.json()["result"]["syntax_errors"]) >= 1

    # 5. C++ (unqualified cout without std::)
    r_cpp = client.post("/api/analyze/static", json={"code": '#include <iostream>\nint main() {\n    cout << "Hello";\n    return 0;\n}\n'})
    assert r_cpp.json()["language"] == "C++"
    assert any("cout" in b["title"] for b in r_cpp.json()["result"]["bugs"])

    # 6. HTML (unclosed <title> and <h1>)
    r_html = client.post("/api/analyze/static", json={"code": "<html>\n<head><title>Test</head>\n<body><h1>Hello</body>\n</html>\n"})
    assert r_html.json()["language"] == "HTML"
    assert len(r_html.json()["result"]["syntax_errors"]) >= 2

    # 7. CSS (missing semicolon)
    r_css = client.post("/api/analyze/static", json={"code": ".container {\n  color: red\n  background: white;\n}\n"})
    assert r_css.json()["language"] == "CSS"
    assert len(r_css.json()["result"]["syntax_errors"]) >= 1

    # 8. SQL (unbounded DELETE)
    r_sql = client.post("/api/analyze/static", json={"code": "DELETE FROM users;"})
    assert r_sql.json()["language"] == "SQL"
    assert len(r_sql.json()["result"]["security_issues"]) >= 1
