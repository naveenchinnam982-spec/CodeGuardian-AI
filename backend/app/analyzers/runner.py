import shutil
from typing import Dict, List, Tuple

from app.analyzers.js_analyzer import run_eslint, run_js_pattern_checks
from app.analyzers.python_analyzer import _find_cli, run_bandit, run_python_ast, run_ruff
from app.analyzers.universal_analyzer import (
    run_c_cpp_analyzer,
    run_css_analyzer,
    run_generic_syntax_tool,
    run_html_analyzer,
    run_java_analyzer,
    run_json_analyzer,
    run_node_js_syntax,
    run_pyright_check,
    run_sql_analyzer,
    run_tsc_check,
    run_xml_analyzer,
    run_yaml_analyzer,
)
from app.schemas.analysis import AnalyzerStatus, CodeIssue

SEVERITY_PENALTY = {
    "Critical": 22,
    "High": 12,
    "Medium": 6,
    "Low": 2,
    "Informational": 0,
}


def get_available_analyzers() -> Dict[str, bool]:
    return {
        "python_ast": True,
        "ruff": _find_cli("ruff") is not None,
        "bandit": _find_cli("bandit") is not None,
        "pyright": _find_cli("pyright") is not None,
        "node_syntax": shutil.which("node") is not None,
        "tsc": shutil.which("tsc") is not None,
        "eslint": shutil.which("eslint") is not None,
        "javac": shutil.which("javac") is not None,
        "gcc": shutil.which("gcc") is not None,
        "g++": shutil.which("g++") is not None,
        "clang": shutil.which("clang") is not None,
        "html_parser": True,
        "css_checker": True,
        "json_parser": True,
        "yaml_parser": True,
        "xml_parser": True,
        "js_static_rules": True,
        "php_lint": shutil.which("php") is not None,
        "bash_syntax": shutil.which("bash") is not None,
        "ruby_syntax": shutil.which("ruby") is not None,
    }


def run_static_analysis(code: str, language: str, filename: str = "untitled") -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    """Run real static analyzers, parsers, and compilers appropriate for the detected language."""
    all_issues: List[CodeIssue] = []
    statuses: List[AnalyzerStatus] = []

    if language == "Python":
        ast_issues, ast_status = run_python_ast(code, filename=filename)
        all_issues.extend(ast_issues)
        statuses.append(ast_status)

        ruff_issues, ruff_status = run_ruff(code)
        all_issues.extend(ruff_issues)
        statuses.append(ruff_status)

        bandit_issues, bandit_status = run_bandit(code)
        all_issues.extend(bandit_issues)
        statuses.append(bandit_status)

        pyright_issues, pyright_status = run_pyright_check(code)
        all_issues.extend(pyright_issues)
        statuses.append(pyright_status)

    elif language in {"JavaScript", "JSX", "React"}:
        if language == "JavaScript":
            node_issues, node_status = run_node_js_syntax(code, filename)
            all_issues.extend(node_issues)
            statuses.append(node_status)

        pattern_issues, pattern_status = run_js_pattern_checks(code, language)
        all_issues.extend(pattern_issues)
        statuses.append(pattern_status)

        eslint_issues, eslint_status = run_eslint(code, language)
        all_issues.extend(eslint_issues)
        statuses.append(eslint_status)

    elif language in {"TypeScript", "TSX", "Angular TypeScript"}:
        tsc_issues, tsc_status = run_tsc_check(code, is_tsx=(language == "TSX"))
        all_issues.extend(tsc_issues)
        statuses.append(tsc_status)

        pattern_issues, pattern_status = run_js_pattern_checks(code, language)
        all_issues.extend(pattern_issues)
        statuses.append(pattern_status)

        eslint_issues, eslint_status = run_eslint(code, "TypeScript")
        all_issues.extend(eslint_issues)
        statuses.append(eslint_status)

    elif language == "Java":
        java_issues, java_statuses = run_java_analyzer(code, filename)
        all_issues.extend(java_issues)
        statuses.extend(java_statuses)

    elif language == "C":
        c_issues, c_statuses = run_c_cpp_analyzer(code, is_cpp=False)
        all_issues.extend(c_issues)
        statuses.extend(c_statuses)

    elif language == "C++":
        cpp_issues, cpp_statuses = run_c_cpp_analyzer(code, is_cpp=True)
        all_issues.extend(cpp_issues)
        statuses.extend(cpp_statuses)

    elif language in {"HTML", "Vue"}:
        html_issues, html_statuses = run_html_analyzer(code)
        all_issues.extend(html_issues)
        statuses.extend(html_statuses)
        # Also run JS security rules on embedded <script> content
        js_issues, js_status = run_js_pattern_checks(code, language)
        if js_issues:
            all_issues.extend(js_issues)
            statuses.append(js_status)

    elif language in {"CSS", "SCSS"}:
        css_issues, css_statuses = run_css_analyzer(code)
        all_issues.extend(css_issues)
        statuses.extend(css_statuses)

    elif language == "SQL":
        sql_issues, sql_statuses = run_sql_analyzer(code)
        all_issues.extend(sql_issues)
        statuses.extend(sql_statuses)

    elif language == "JSON":
        j_issues, j_statuses = run_json_analyzer(code)
        all_issues.extend(j_issues)
        statuses.extend(j_statuses)

    elif language == "YAML":
        y_issues, y_statuses = run_yaml_analyzer(code)
        all_issues.extend(y_issues)
        statuses.extend(y_statuses)

    elif language == "XML":
        x_issues, x_statuses = run_xml_analyzer(code)
        all_issues.extend(x_issues)
        statuses.extend(x_statuses)

    else:
        gen_issues, gen_statuses = run_generic_syntax_tool(code, language)
        all_issues.extend(gen_issues)
        statuses.extend(gen_statuses)

    return deduplicate_issues(all_issues), statuses


def _normalize_key(issue: CodeIssue) -> Tuple:
    line_bucket = issue.line_number or 0
    rule_sig = (issue.rule_id or "").upper()
    if rule_sig in {"DANGEROUS_EVAL_EXEC", "B307", "B102", "S307", "S102"}:
        rule_sig = "EVAL_EXEC"
    elif rule_sig in {"OS_SYSTEM_CALL", "SUBPROCESS_SHELL_TRUE", "B602", "B605", "S602", "S605"}:
        rule_sig = "SHELL_INJECTION"
    elif rule_sig in {"UNSAFE_PICKLE", "B301", "B403", "S301"}:
        rule_sig = "PICKLE"
    elif rule_sig in {"BARE_EXCEPT", "E722"}:
        rule_sig = "BARE_EXCEPT"
    elif rule_sig in {"HARDCODED_SECRET", "B105", "B106", "S105", "S106"}:
        rule_sig = "SECRET"
    elif rule_sig in {"SYNTAX_ERROR", "E999", "INVALID-SYNTAX"}:
        rule_sig = "SYNTAX_ERROR"
    else:
        words = [w for w in issue.title.lower().split() if len(w) > 3]
        rule_sig = " ".join(sorted(words[:3]))
    return (issue.category, line_bucket, rule_sig)


def deduplicate_issues(issues: List[CodeIssue]) -> List[CodeIssue]:
    seen: Dict[Tuple, CodeIssue] = {}
    severity_rank = {"Critical": 5, "High": 4, "Medium": 3, "Low": 2, "Informational": 1}

    for issue in issues:
        key = _normalize_key(issue)
        if key not in seen:
            seen[key] = issue
        else:
            existing = seen[key]
            existing_static = existing.verification == "Confirmed static analysis"
            new_static = issue.verification == "Confirmed static analysis"
            if (new_static and not existing_static) or (
                new_static == existing_static
                and severity_rank.get(issue.severity, 0) > severity_rank.get(existing.severity, 0)
            ):
                seen[key] = issue
    return list(seen.values())


def compute_score_and_risk(issues: List[CodeIssue]) -> Tuple[int, str]:
    penalty = sum(SEVERITY_PENALTY.get(i.severity, 0) for i in issues)
    score = max(0, min(100, 100 - penalty))

    severities = {i.severity for i in issues}
    if "Critical" in severities:
        risk = "Critical"
    elif "High" in severities:
        risk = "High"
    elif "Medium" in severities:
        risk = "Medium"
    elif "Low" in severities:
        risk = "Low"
    else:
        risk = "Minimal"

    return score, risk
