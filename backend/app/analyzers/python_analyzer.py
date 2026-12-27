import ast
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import List, Tuple


def _find_cli(name: str) -> str | None:
    """Locate a CLI executable on PATH or beside the active Python interpreter."""
    found = shutil.which(name)
    if found:
        return found
    bin_dir = os.path.dirname(sys.executable)
    for candidate in (os.path.join(bin_dir, name), os.path.join(bin_dir, f"{name}.exe")):
        if os.path.isfile(candidate):
            return candidate
    return None

from app.schemas.analysis import AnalyzerStatus, CodeIssue

logger = logging.getLogger(__name__)

# Patterns indicating potential hardcoded secrets (low false-positive heuristics)
SECRET_ASSIGN_RE = re.compile(
    r"""(?i)(api_key|apikey|secret_key|password|passwd|access_token|private_key)\s*=\s*['"]([^'"]{6,})['"]"""
)
PLACEHOLDER_SECRET_VALUES = {
    "changeme",
    "your_api_key",
    "your_gemini_api_key",
    "example",
    "placeholder",
    "xxxxxxxx",
    "test",
    "dummy",
    "none",
}


def _safe_temp_py(code: str) -> str:
    fd, path = tempfile.mkstemp(prefix="cg_py_", suffix=".py")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            tmp.write(code)
    except Exception:
        if os.path.exists(path):
            os.unlink(path)
        raise
    return path


def run_python_ast(code: str, filename: str = "input.py") -> Tuple[List[CodeIssue], AnalyzerStatus]:
    """Run built-in Python AST checks without executing submitted code."""
    issues: List[CodeIssue] = []
    idx = 1

    try:
        tree = ast.parse(code, filename=filename)
    except SyntaxError as exc:
        issues.append(
            CodeIssue(
                id=f"AST-{idx:03d}",
                title=f"Python {type(exc).__name__}: {exc.msg}",
                category="Syntax Error",
                severity="Critical",
                line_number=exc.lineno or 1,
                column_number=exc.offset if isinstance(exc.offset, int) and exc.offset >= 1 else None,
                rule_id="SYNTAX_ERROR",
                tool="Python AST",
                description=f"The source code failed to parse: {exc.msg}.",
                impact="The module cannot compile or execute until the syntax error is fixed.",
                recommendation="Correct the syntax around the highlighted line and re-run analysis.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        )
        return issues, AnalyzerStatus(
            name="Python AST",
            executed=True,
            status="executed",
            message="Parsed with syntax error detected.",
            findings_count=len(issues),
        )

    for node in ast.walk(tree):
        # Bare except blocks
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(
                CodeIssue(
                    id=f"AST-{idx:03d}",
                    title="Bare except clause swallows all exceptions",
                    category="Code Quality",
                    severity="Medium",
                    line_number=getattr(node, "lineno", None),
                    rule_id="BARE_EXCEPT",
                    tool="Python AST",
                    description="Using 'except:' without specifying an exception catches SystemExit and KeyboardInterrupt as well as unexpected bugs.",
                    impact="Masks real failures and makes debugging or graceful shutdown difficult.",
                    recommendation="Catch specific exception types (e.g., 'except ValueError as exc:').",
                    code_example="try:\n    ...\nexcept ValueError as exc:\n    logger.warning('Invalid value: %s', exc)",
                    confidence="High",
                    verification="Confirmed static analysis",
                )
            )
            idx += 1

        # Mutable default arguments
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defaults = list(node.args.defaults) + [
                d for d in node.args.kw_defaults if d is not None
            ]
            for default in defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append(
                        CodeIssue(
                            id=f"AST-{idx:03d}",
                            title=f"Mutable default argument in function '{node.name}'",
                            category="Bug",
                            severity="Medium",
                            line_number=getattr(default, "lineno", getattr(node, "lineno", None)),
                            rule_id="MUTABLE_DEFAULT",
                            tool="Python AST",
                            description="Default list, dict, or set arguments are shared across all calls to this function.",
                            impact="State from one function call leaks into subsequent calls, causing subtle bugs.",
                            recommendation="Use None as the default value and initialize the container inside the function body.",
                            code_example=f"def {node.name}(items=None):\n    if items is None:\n        items = []",
                            confidence="High",
                            verification="Confirmed static analysis",
                        )
                    )
                    idx += 1

        # Dangerous calls: eval, exec, pickle.loads, os.system
        if isinstance(node, ast.Call):
            func_name = None
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                func_name = f"{node.func.value.id}.{node.func.attr}"

            if func_name in {"eval", "exec"}:
                issues.append(
                    CodeIssue(
                        id=f"AST-{idx:03d}",
                        title=f"Use of dangerous built-in '{func_name}()'",
                        category="Security",
                        severity="Critical",
                        line_number=getattr(node, "lineno", None),
                        rule_id="DANGEROUS_EVAL_EXEC",
                        tool="Python AST",
                        description=f"'{func_name}()' executes arbitrary Python code at runtime.",
                        impact="If untrusted input reaches this call, it enables Remote Code Execution (RCE).",
                        recommendation="Replace with safe parsing (e.g., ast.literal_eval or json.loads) or explicit dispatch logic.",
                        reference_url="https://cwe.mitre.org/data/definitions/94.html",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1
            elif func_name == "os.system":
                issues.append(
                    CodeIssue(
                        id=f"AST-{idx:03d}",
                        title="Use of 'os.system()' invokes a shell",
                        category="Security",
                        severity="High",
                        line_number=getattr(node, "lineno", None),
                        rule_id="OS_SYSTEM_CALL",
                        tool="Python AST",
                        description="'os.system()' passes a command string directly through the system shell.",
                        impact="Susceptible to OS command injection if any part of the command comes from external input.",
                        recommendation="Use subprocess.run([...], shell=False, check=True) with an argument list.",
                        reference_url="https://cwe.mitre.org/data/definitions/78.html",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1
            elif func_name in {"subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output"}:
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        issues.append(
                            CodeIssue(
                                id=f"AST-{idx:03d}",
                                title=f"'{func_name}()' called with shell=True",
                                category="Security",
                                severity="High",
                                line_number=getattr(node, "lineno", None),
                                rule_id="SUBPROCESS_SHELL_TRUE",
                                tool="Python AST",
                                description="Enabling shell=True invokes a command shell and interprets shell metacharacters.",
                                impact="Creates command injection risk if dynamic values are interpolated into the command.",
                                recommendation="Pass command arguments as a list and keep shell=False.",
                                reference_url="https://cwe.mitre.org/data/definitions/78.html",
                                confidence="High",
                                verification="Confirmed static analysis",
                            )
                        )
                        idx += 1
            elif func_name in {"pickle.load", "pickle.loads"}:
                issues.append(
                    CodeIssue(
                        id=f"AST-{idx:03d}",
                        title=f"Unsafe deserialization via '{func_name}()'",
                        category="Security",
                        severity="High",
                        line_number=getattr(node, "lineno", None),
                        rule_id="UNSAFE_PICKLE",
                        tool="Python AST",
                        description="Deserializing untrusted pickle data can execute arbitrary code during object reconstruction.",
                        impact="Arbitrary code execution when loading attacker-controlled payloads.",
                        recommendation="Use JSON or another data-only serialization format for untrusted data.",
                        reference_url="https://cwe.mitre.org/data/definitions/502.html",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1

    # Check obvious hardcoded credentials in source lines
    for line_no, line in enumerate(code.splitlines(), start=1):
        match = SECRET_ASSIGN_RE.search(line)
        if match:
            val = match.group(2).strip().lower()
            if val not in PLACEHOLDER_SECRET_VALUES and not val.startswith("os."):
                issues.append(
                    CodeIssue(
                        id=f"AST-{idx:03d}",
                        title="Potential hardcoded secret or credential",
                        category="Security",
                        severity="High",
                        line_number=line_no,
                        rule_id="HARDCODED_SECRET",
                        tool="Python AST",
                        description=f"Variable '{match.group(1)}' appears to be assigned a hardcoded literal secret.",
                        impact="Exposed credentials in source control or logs can lead to unauthorized access.",
                        recommendation="Load secrets from environment variables or a dedicated secrets manager.",
                        reference_url="https://cwe.mitre.org/data/definitions/798.html",
                        confidence="Medium",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1

    return issues, AnalyzerStatus(
        name="Python AST",
        executed=True,
        status="executed",
        message="AST structural and security check completed.",
        findings_count=len(issues),
    )


def _ruff_category(rule_code: str) -> str:
    if rule_code.startswith("S"):
        return "Security"
    if rule_code.startswith(("E9", "F821", "F822", "F823", "B0")):
        return "Bug"
    if rule_code.startswith("PERF"):
        return "Performance"
    return "Code Quality"


def _ruff_severity(rule_code: str) -> str:
    if rule_code.startswith(("E9", "F821")):
        return "Critical"
    if rule_code.startswith(("S1", "S3", "S6")):
        return "High"
    if rule_code.startswith(("F", "B", "S")):
        return "Medium"
    if rule_code.startswith(("PERF", "E", "W")):
        return "Low"
    return "Informational"


def run_ruff(code: str) -> Tuple[List[CodeIssue], AnalyzerStatus]:
    ruff_bin = _find_cli("ruff")
    if not ruff_bin:
        return [], AnalyzerStatus(
            name="Ruff",
            executed=False,
            status="unavailable",
            message="Ruff is not installed or not available in PATH.",
        )

    path = _safe_temp_py(code)
    try:
        proc = subprocess.run(
            [ruff_bin, "check", "--output-format", "json", "--no-cache", "--select", "E,F,W,B,S,PERF", path],
            capture_output=True,
            text=True,
            timeout=20,
            shell=False,
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            return [], AnalyzerStatus(
                name="Ruff",
                executed=True,
                status="executed",
                message="Ruff completed with no findings.",
                findings_count=0,
            )
        data = json.loads(raw)
        issues: List[CodeIssue] = []
        for idx, item in enumerate(data[:50], start=1):
            code_id = item.get("code") or "RUFF"
            loc = item.get("location") or {}
            line_no = loc.get("row")
            end_loc = item.get("end_location") or {}
            issues.append(
                CodeIssue(
                    id=f"RUFF-{idx:03d}",
                    title=f"[{code_id}] {item.get('message', 'Lint finding')[:150]}",
                    category=_ruff_category(code_id),
                    severity=_ruff_severity(code_id),
                    line_number=line_no if isinstance(line_no, int) and line_no >= 1 else None,
                    column_number=loc.get("column") if isinstance(loc.get("column"), int) and loc.get("column") >= 1 else None,
                    end_line_number=end_loc.get("row") if isinstance(end_loc.get("row"), int) and end_loc.get("row") >= 1 else None,
                    rule_id=code_id,
                    tool="Ruff",
                    description=item.get("message", "Ruff reported a static analysis issue."),
                    impact="May indicate a bug, maintainability problem, or security smell.",
                    recommendation=(item.get("fix") or {}).get("message") or f"Review Ruff rule {code_id} and update the code.",
                    reference_url=item.get("url"),
                    confidence="High",
                    verification="Confirmed static analysis",
                )
            )
        return issues, AnalyzerStatus(
            name="Ruff",
            executed=True,
            status="executed",
            message=f"Ruff completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    except subprocess.TimeoutExpired:
        return [], AnalyzerStatus(
            name="Ruff",
            executed=False,
            status="error",
            message="Ruff timed out during analysis.",
        )
    except Exception as exc:
        logger.warning("Ruff execution error: %s", exc)
        return [], AnalyzerStatus(
            name="Ruff",
            executed=False,
            status="error",
            message="Ruff encountered an error while parsing results.",
        )
    finally:
        if os.path.exists(path):
            os.unlink(path)


def _bandit_severity(sev: str) -> str:
    mapping = {
        "HIGH": "High",
        "MEDIUM": "Medium",
        "LOW": "Low",
    }
    return mapping.get((sev or "").upper(), "Informational")


def _bandit_confidence(conf: str) -> str:
    mapping = {"HIGH": "High", "MEDIUM": "Medium", "LOW": "Low"}
    return mapping.get((conf or "").upper(), "Medium")


def run_bandit(code: str) -> Tuple[List[CodeIssue], AnalyzerStatus]:
    bandit_bin = _find_cli("bandit")
    if not bandit_bin:
        return [], AnalyzerStatus(
            name="Bandit",
            executed=False,
            status="unavailable",
            message="Bandit is not installed or not available in PATH.",
        )

    path = _safe_temp_py(code)
    try:
        proc = subprocess.run(
            [bandit_bin, "-f", "json", "-q", path],
            capture_output=True,
            text=True,
            timeout=25,
            shell=False,
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            return [], AnalyzerStatus(
                name="Bandit",
                executed=True,
                status="executed",
                message="Bandit completed with no security findings.",
                findings_count=0,
            )
        payload = json.loads(raw)
        results = payload.get("results") or []
        issues: List[CodeIssue] = []
        for idx, item in enumerate(results[:50], start=1):
            test_id = item.get("test_id") or "BANDIT"
            line_no = item.get("line_number")
            cwe = item.get("issue_cwe") or {}
            ref_url = cwe.get("link") or item.get("more_info")
            sev = _bandit_severity(item.get("issue_severity", "LOW"))
            # Escalate RCE / critical injection checks with high confidence
            if test_id in {"B307", "B102", "B602", "B605"} and sev == "High":
                sev = "Critical"
            issues.append(
                CodeIssue(
                    id=f"BANDIT-{idx:03d}",
                    title=f"[{test_id}] {item.get('issue_text', 'Security issue')[:150]}",
                    category="Security",
                    severity=sev,
                    line_number=line_no if isinstance(line_no, int) and line_no >= 1 else None,
                    rule_id=test_id,
                    tool="Bandit",
                    description=item.get("issue_text", "Bandit identified a potential security vulnerability."),
                    impact=f"Security check {item.get('test_name', test_id)} flagged this pattern with {item.get('issue_confidence', 'unknown').lower()} confidence.",
                    recommendation=f"Consult security guidance for {test_id} and remediate the unsafe pattern.",
                    reference_url=ref_url,
                    confidence=_bandit_confidence(item.get("issue_confidence", "MEDIUM")),
                    verification="Confirmed static analysis",
                )
            )
        return issues, AnalyzerStatus(
            name="Bandit",
            executed=True,
            status="executed",
            message=f"Bandit completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    except subprocess.TimeoutExpired:
        return [], AnalyzerStatus(
            name="Bandit",
            executed=False,
            status="error",
            message="Bandit timed out during security scan.",
        )
    except Exception as exc:
        logger.warning("Bandit execution error: %s", exc)
        return [], AnalyzerStatus(
            name="Bandit",
            executed=False,
            status="error",
            message="Bandit encountered an error while parsing results.",
        )
    finally:
        if os.path.exists(path):
            os.unlink(path)
