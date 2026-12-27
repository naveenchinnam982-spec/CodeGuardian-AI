import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from typing import List, Tuple

from app.schemas.analysis import AnalyzerStatus, CodeIssue

logger = logging.getLogger(__name__)

# Targeted static security patterns for JavaScript / TypeScript
JS_PATTERNS = [
    (
        re.compile(r"\beval\s*\("),
        "JS-SEC-001",
        "Use of eval() allows arbitrary code execution",
        "Security",
        "Critical",
        "eval() executes a string as JavaScript code, creating severe injection/RCE risk if input is untrusted.",
        "Replace eval() with JSON.parse() for data or safe explicit parsing logic.",
        "https://cwe.mitre.org/data/definitions/95.html",
    ),
    (
        re.compile(r"dangerouslySetInnerHTML"),
        "JS-SEC-002",
        "React dangerouslySetInnerHTML usage",
        "Security",
        "High",
        "Injecting raw HTML bypasses React's built-in XSS escaping.",
        "Avoid dangerouslySetInnerHTML or strictly sanitize HTML with a vetted library such as DOMPurify.",
        "https://cwe.mitre.org/data/definitions/79.html",
    ),
    (
        re.compile(r"\.innerHTML\s*="),
        "JS-SEC-003",
        "Direct innerHTML assignment risks XSS",
        "Security",
        "High",
        "Assigning untrusted content to innerHTML allows script injection (Cross-Site Scripting).",
        "Use textContent for plain text or sanitize markup with DOMPurify before rendering.",
        "https://cwe.mitre.org/data/definitions/79.html",
    ),
    (
        re.compile(r"\bdocument\.write\s*\("),
        "JS-SEC-004",
        "Use of document.write() risks XSS and degrades rendering",
        "Security",
        "Medium",
        "document.write() can inject unsafe HTML and blocks parsing.",
        "Use standard DOM APIs such as createElement() and appendChild().",
        "https://cwe.mitre.org/data/definitions/79.html",
    ),
    (
        re.compile(r"\bnew\s+Function\s*\("),
        "JS-SEC-005",
        "Dynamic code generation via new Function()",
        "Security",
        "High",
        "new Function() compiles arbitrary strings into executable code.",
        "Avoid dynamic code generation and replace with explicit logic or lookup maps.",
        "https://cwe.mitre.org/data/definitions/95.html",
    ),
    (
        re.compile(r"""(?i)(api_?key|secret|password|token)\s*[:=]\s*['"][^'"]{8,}['"]"""),
        "JS-SEC-006",
        "Potential hardcoded credential or API token",
        "Security",
        "High",
        "Embedding secrets directly in JavaScript/TypeScript exposes them in source control and client bundles.",
        "Move secrets to server-side environment variables and never bundle secrets in frontend code.",
        "https://cwe.mitre.org/data/definitions/798.html",
    ),
    (
        re.compile(r"\bchild_process\.(exec|execSync)\s*\("),
        "JS-SEC-007",
        "Shell execution via child_process.exec()",
        "Security",
        "High",
        "exec() invokes a command shell and is vulnerable to command injection when dynamic strings are passed.",
        "Use execFile() or spawn() with an explicit argument array and shell: false.",
        "https://cwe.mitre.org/data/definitions/78.html",
    ),
]


def run_js_pattern_checks(code: str, language: str) -> Tuple[List[CodeIssue], AnalyzerStatus]:
    """Run safe regex-based static pattern checks for JS/TS without executing code."""
    issues: List[CodeIssue] = []
    idx = 1
    lines = code.splitlines()
    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("//") or stripped.startswith("*"):
            continue
        for regex, rule_id, title, category, severity, desc, rec, ref_url in JS_PATTERNS:
            if regex.search(line):
                issues.append(
                    CodeIssue(
                        id=f"JS-{idx:03d}",
                        title=title,
                        category=category,
                        severity=severity,
                        line_number=line_no,
                        rule_id=rule_id,
                        tool=f"{language} Static Rules",
                        description=desc,
                        impact="Flagged by static pattern analysis; review whether untrusted data can reach this sink.",
                        recommendation=rec,
                        reference_url=ref_url,
                        confidence="Medium",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1

    # Lightweight undefined identifier check inside console.log/warn/error(...) calls
    js_globals = {
        "console", "window", "document", "Math", "JSON", "Object", "Array", "String",
        "Number", "Boolean", "Date", "Promise", "Error", "RegExp", "Map", "Set",
        "process", "globalThis", "undefined", "null", "true", "false", "NaN", "Infinity",
        "parseInt", "parseFloat", "isNaN", "fetch", "setTimeout", "setInterval",
    }
    declared: set[str] = set()
    for m in re.finditer(r"\b(?:const|let|var)\s+([A-Za-z_$]\w*)", code):
        declared.add(m.group(1))
    for m in re.finditer(r"\bfunction\s+([A-Za-z_$]\w*)\s*\(([^)]*)\)", code):
        declared.add(m.group(1))
        for param in m.group(2).split(","):
            pname = param.strip().split("=")[0].split(":")[0].strip()
            if pname and re.match(r"^[A-Za-z_$]\w*$", pname):
                declared.add(pname)
    for m in re.finditer(r"\bimport\s+(?:(?:\*\s+as\s+)?([A-Za-z_$]\w*)|\{([^}]+)\})", code):
        if m.group(1):
            declared.add(m.group(1))
        if m.group(2):
            for spec in m.group(2).split(","):
                alias = spec.strip().split(" as ")[-1].strip()
                if alias:
                    declared.add(alias)
    for m in re.finditer(r"\b([A-Za-z_$]\w*)\s*=>", code):
        declared.add(m.group(1))

    for line_no, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith(("//", "*")):
            continue
        for call in re.finditer(r"\bconsole\.(?:log|warn|error|info)\s*\(\s*([A-Za-z_$]\w*)\s*\)", line):
            ident = call.group(1)
            if ident not in declared and ident not in js_globals:
                col_no = call.start(1) + 1
                issues.append(
                    CodeIssue(
                        id=f"JS-UNDEF-{line_no}",
                        title=f"Undefined variable '{ident}'",
                        category="Bug",
                        severity="Critical",
                        line_number=line_no,
                        column_number=col_no,
                        rule_id="JS_NO_UNDEF",
                        tool=f"{language} Static Rules",
                        description=f"Identifier '{ident}' is passed to console output without being declared in this scope.",
                        impact="Throws a ReferenceError at runtime.",
                        recommendation=f"Declare '{ident}' before using it, or reference an existing variable.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )

    return issues, AnalyzerStatus(
        name=f"{language} Static Rules",
        executed=True,
        status="executed",
        message=f"Pattern-based static checks completed with {len(issues)} finding(s).",
        findings_count=len(issues),
    )


def run_eslint(code: str, language: str) -> Tuple[List[CodeIssue], AnalyzerStatus]:
    """Run ESLint if installed on PATH."""
    eslint_bin = shutil.which("eslint")
    if not eslint_bin:
        return [], AnalyzerStatus(
            name="ESLint",
            executed=False,
            status="unavailable",
            message="ESLint CLI is not installed in PATH. Pattern-based static checks were used instead.",
        )

    suffix = ".ts" if language == "TypeScript" else ".js"
    fd, path = tempfile.mkstemp(prefix="cg_js_", suffix=suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            tmp.write(code)
        proc = subprocess.run(
            [eslint_bin, "--format", "json", "--no-ignore", path],
            capture_output=True,
            text=True,
            timeout=20,
            shell=False,
        )
        raw = (proc.stdout or "").strip()
        if not raw or not raw.startswith("["):
            # ESLint 9 requires flat config; if unconfigured, report unavailable cleanly
            err_msg = (proc.stderr or "").strip()
            if "eslint.config" in err_msg or "configuration file" in err_msg.lower():
                return [], AnalyzerStatus(
                    name="ESLint",
                    executed=False,
                    status="unavailable",
                    message="ESLint is installed but no eslint.config file is available for standalone snippets.",
                )
            return [], AnalyzerStatus(
                name="ESLint",
                executed=True,
                status="executed",
                message="ESLint completed with no findings.",
                findings_count=0,
            )

        data = json.loads(raw)
        issues: List[CodeIssue] = []
        idx = 1
        for file_report in data:
            for msg in (file_report.get("messages") or [])[:50]:
                sev = "High" if msg.get("severity") == 2 else "Medium"
                rule = msg.get("ruleId") or "eslint"
                issues.append(
                    CodeIssue(
                        id=f"ESLINT-{idx:03d}",
                        title=f"[{rule}] {msg.get('message', 'ESLint finding')[:150]}",
                        category="Bug" if msg.get("fatal") else "Code Quality",
                        severity="Critical" if msg.get("fatal") else sev,
                        line_number=msg.get("line") if isinstance(msg.get("line"), int) and msg.get("line") >= 1 else None,
                        end_line_number=msg.get("endLine") if isinstance(msg.get("endLine"), int) and msg.get("endLine") >= 1 else None,
                        rule_id=rule,
                        tool="ESLint",
                        description=msg.get("message", "ESLint reported an issue."),
                        impact="May indicate syntax, correctness, or code quality problems.",
                        recommendation=f"Review ESLint rule '{rule}' and resolve the flagged issue.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1

        return issues, AnalyzerStatus(
            name="ESLint",
            executed=True,
            status="executed",
            message=f"ESLint completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    except subprocess.TimeoutExpired:
        return [], AnalyzerStatus(
            name="ESLint",
            executed=False,
            status="error",
            message="ESLint timed out during analysis.",
        )
    except Exception as exc:
        logger.warning("ESLint execution error: %s", exc)
        return [], AnalyzerStatus(
            name="ESLint",
            executed=False,
            status="error",
            message="ESLint encountered an error while running.",
        )
    finally:
        if os.path.exists(path):
            os.unlink(path)
