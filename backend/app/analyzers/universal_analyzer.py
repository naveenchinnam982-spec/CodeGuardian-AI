import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import List, Optional, Tuple

import yaml
from app.analyzers.python_analyzer import _find_cli
from app.schemas.analysis import AnalyzerStatus, CodeIssue

logger = logging.getLogger(__name__)


def _write_temp(code: str, suffix: str) -> str:
    fd, path = tempfile.mkstemp(prefix="cg_uni_", suffix=suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            tmp.write(code)
    except Exception:
        if os.path.exists(path):
            os.unlink(path)
        raise
    return path


def _check_balanced_delimiters(code: str, language: str) -> List[CodeIssue]:
    """Safe, language-agnostic brace/paren/bracket balance checker skipping strings and comments."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    closers = {v: k for k, v in pairs.items()}
    stack: List[Tuple[str, int]] = []
    in_single = False
    in_double = False
    in_block_comment = False
    escaped = False
    lines = code.splitlines()

    for line_no, line in enumerate(lines, start=1):
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            nxt = line[i + 1] if i + 1 < n else ""
            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue
            if escaped:
                escaped = False
                i += 1
                continue
            if (in_single or in_double) and ch == "\\":
                escaped = True
                i += 1
                continue
            if not in_single and not in_double:
                if ch == "/" and nxt == "/":
                    break
                if ch == "/" and nxt == "*":
                    in_block_comment = True
                    i += 2
                    continue
                if language in {"Python", "Shell", "Ruby", "YAML"} and ch == "#":
                    break
            if ch == "'" and not in_double:
                in_single = not in_single
            elif ch == '"' and not in_single:
                in_double = not in_double
            elif not in_single and not in_double:
                if ch in pairs:
                    stack.append((ch, line_no))
                elif ch in closers:
                    if not stack or stack[-1][0] != closers[ch]:
                        return [
                            CodeIssue(
                                id="SYN-001",
                                title=f"Unmatched closing delimiter '{ch}'",
                                category="Syntax Error",
                                severity="Critical",
                                line_number=line_no,
                                rule_id="UNMATCHED_DELIMITER",
                                tool=f"{language} Syntax Checker",
                                description=f"Found unexpected '{ch}' with no matching opening '{closers[ch]}'.",
                                impact="Causes syntax or compilation failure.",
                                recommendation=f"Remove the extra '{ch}' or add the missing opening '{closers[ch]}'.",
                                confidence="High",
                                verification="Confirmed static analysis",
                            )
                        ]
                    stack.pop()
            i += 1

    if stack:
        ch, ln = stack[-1]
        return [
            CodeIssue(
                id="SYN-002",
                title=f"Unclosed delimiter '{ch}'",
                category="Syntax Error",
                severity="Critical",
                line_number=ln,
                rule_id="UNCLOSED_DELIMITER",
                tool=f"{language} Syntax Checker",
                description=f"Opening '{ch}' on line {ln} is never closed with '{pairs[ch]}'.",
                impact="Causes syntax or compilation failure.",
                recommendation=f"Add the matching closing '{pairs[ch]}'.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        ]
    return []


def run_node_js_syntax(code: str, filename: str = "snippet.js") -> Tuple[List[CodeIssue], AnalyzerStatus]:
    """Use `node --check` to verify JS syntax WITHOUT executing code."""
    node_bin = shutil.which("node")
    if not node_bin:
        return [], AnalyzerStatus(
            name="Node.js Syntax Check",
            executed=False,
            status="unavailable",
            message="Node.js is not available on PATH.",
        )

    suffix = ".mjs" if re.search(r"(?m)^\s*(?:import|export)\s+", code) else ".js"
    path = _write_temp(code, suffix)
    try:
        proc = subprocess.run(
            [node_bin, "--check", path],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
        )
        if proc.returncode == 0:
            return [], AnalyzerStatus(
                name="Node.js Syntax Check",
                executed=True,
                status="executed",
                message="JavaScript syntax parsed cleanly (code was not executed).",
                findings_count=0,
            )

        err = (proc.stderr or proc.stdout or "").strip()
        line_match = re.search(r":(\d+)(?:\n|$)", err)
        line_no = int(line_match.group(1)) if line_match else None
        msg_match = re.search(r"(SyntaxError:[^\n]+)", err)
        title = msg_match.group(1)[:180] if msg_match else "JavaScript Syntax Error"
        issue = CodeIssue(
            id="NODE-001",
            title=title,
            category="Syntax Error",
            severity="Critical",
            line_number=line_no,
            rule_id="JS_SYNTAX_ERROR",
            tool="Node.js Syntax Check",
            description=err[:600] or "Node.js reported a syntax error while parsing.",
            impact="Code cannot be parsed or executed until the syntax error is resolved.",
            recommendation="Fix the syntax error near the highlighted line and re-verify.",
            confidence="High",
            verification="Confirmed static analysis",
        )
        return [issue], AnalyzerStatus(
            name="Node.js Syntax Check",
            executed=True,
            status="executed",
            message="JavaScript syntax error detected.",
            findings_count=1,
        )
    except subprocess.TimeoutExpired:
        return [], AnalyzerStatus(name="Node.js Syntax Check", executed=False, status="error", message="Syntax check timed out.")
    finally:
        if os.path.exists(path):
            os.unlink(path)


def run_tsc_check(code: str, is_tsx: bool = False) -> Tuple[List[CodeIssue], AnalyzerStatus]:
    tsc_bin = shutil.which("tsc")
    if not tsc_bin:
        return [], AnalyzerStatus(
            name="TypeScript Compiler (tsc)",
            executed=False,
            status="unavailable",
            message="tsc is not installed on PATH. Heuristic static checks ran instead.",
        )
    suffix = ".tsx" if is_tsx else ".ts"
    path = _write_temp(code, suffix)
    try:
        args = [tsc_bin, "--noEmit", "--strict", "--skipLibCheck", path]
        if is_tsx:
            args.extend(["--jsx", "react-jsx"])
        proc = subprocess.run(args, capture_output=True, text=True, timeout=20, shell=False)
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        issues: List[CodeIssue] = []
        for idx, match in enumerate(re.finditer(r"\((\d+),\d+\):\s*error\s*(TS\d+):\s*(.+)", out), start=1):
            ln, rule, msg = int(match.group(1)), match.group(2), match.group(3).strip()
            issues.append(
                CodeIssue(
                    id=f"TSC-{idx:03d}",
                    title=f"[{rule}] {msg[:150]}",
                    category="Syntax Error" if rule in {"TS1005", "TS1109", "TS1128"} else "Bug",
                    severity="Critical" if rule.startswith("TS1") else "High",
                    line_number=ln,
                    rule_id=rule,
                    tool="TypeScript Compiler (tsc)",
                    description=msg,
                    impact="Prevents clean TypeScript compilation.",
                    recommendation=f"Resolve TypeScript diagnostic {rule}.",
                    confidence="High",
                    verification="Confirmed static analysis",
                )
            )
            if idx >= 40:
                break
        return issues, AnalyzerStatus(
            name="TypeScript Compiler (tsc)",
            executed=True,
            status="executed",
            message=f"tsc --noEmit completed with {len(issues)} diagnostic(s).",
            findings_count=len(issues),
        )
    except subprocess.TimeoutExpired:
        return [], AnalyzerStatus(name="TypeScript Compiler (tsc)", executed=False, status="error", message="tsc timed out.")
    finally:
        if os.path.exists(path):
            os.unlink(path)


def run_pyright_check(code: str) -> Tuple[List[CodeIssue], AnalyzerStatus]:
    pyright_bin = _find_cli("pyright")
    if not pyright_bin:
        return [], AnalyzerStatus(
            name="Pyright",
            executed=False,
            status="unavailable",
            message="Pyright is not installed on PATH or venv. Ruff and Python AST ran instead.",
        )
    path = _write_temp(code, ".py")
    try:
        proc = subprocess.run([pyright_bin, "--outputjson", path], capture_output=True, text=True, timeout=25, shell=False)
        raw = (proc.stdout or "").strip()
        data = json.loads(raw) if raw else {}
        issues: List[CodeIssue] = []
        for idx, diag in enumerate((data.get("generalDiagnostics") or [])[:40], start=1):
            sev_raw = (diag.get("severity") or "warning").lower()
            sev = "High" if sev_raw == "error" else "Medium" if sev_raw == "warning" else "Low"
            ln = ((diag.get("range") or {}).get("start") or {}).get("line")
            issues.append(
                CodeIssue(
                    id=f"PYRIGHT-{idx:03d}",
                    title=str(diag.get("message", "Type issue"))[:160],
                    category="Bug" if sev_raw == "error" else "Code Quality",
                    severity=sev,
                    line_number=(ln + 1) if isinstance(ln, int) and ln >= 0 else None,
                    rule_id=diag.get("rule"),
                    tool="Pyright",
                    description=str(diag.get("message", "")),
                    impact="Potential type mismatch or runtime attribute/name error.",
                    recommendation="Fix the type annotation or incorrect reference reported by Pyright.",
                    confidence="High",
                    verification="Confirmed static analysis",
                )
            )
        return issues, AnalyzerStatus(
            name="Pyright",
            executed=True,
            status="executed",
            message=f"Pyright completed with {len(issues)} diagnostic(s).",
            findings_count=len(issues),
        )
    except Exception:
        return [], AnalyzerStatus(name="Pyright", executed=False, status="error", message="Pyright execution failed.")
    finally:
        if os.path.exists(path):
            os.unlink(path)


def run_java_analyzer(code: str, filename: str = "Main.java") -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    issues: List[CodeIssue] = []
    statuses: List[AnalyzerStatus] = []
    javac_bin = shutil.which("javac")

    if javac_bin:
        temp_dir = tempfile.mkdtemp(prefix="cg_java_")
        class_match = re.search(r"\bpublic\s+class\s+([A-Za-z_]\w*)", code)
        java_name = f"{class_match.group(1)}.java" if class_match else "Main.java"
        src_path = os.path.join(temp_dir, java_name)
        try:
            with open(src_path, "w", encoding="utf-8") as f:
                f.write(code)
            proc = subprocess.run(
                [javac_bin, "-Xlint:all", "-d", temp_dir, src_path],
                capture_output=True,
                text=True,
                timeout=20,
                shell=False,
            )
            err = (proc.stderr or "") + "\n" + (proc.stdout or "")
            idx = 1
            for match in re.finditer(r"\.java:(\d+):\s*(error|warning):\s*(.+)", err):
                ln, kind, msg = int(match.group(1)), match.group(2), match.group(3).strip()
                issues.append(
                    CodeIssue(
                        id=f"JAVAC-{idx:03d}",
                        title=msg[:160],
                        category="Syntax Error" if kind == "error" and any(w in msg.lower() for w in ("expected", "illegal", "reached end")) else ("Bug" if kind == "error" else "Code Quality"),
                        severity="Critical" if kind == "error" else "Low",
                        line_number=ln,
                        rule_id=f"JAVAC_{kind.upper()}",
                        tool="javac",
                        description=msg,
                        impact="Compilation fails until resolved." if kind == "error" else "Compiler warning may indicate a defect.",
                        recommendation="Fix the Java statement at the highlighted line.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1
            statuses.append(
                AnalyzerStatus(
                    name="javac",
                    executed=True,
                    status="executed",
                    message=f"javac syntax/compile check completed with {len(issues)} diagnostic(s) (bytecode was not executed).",
                    findings_count=len(issues),
                )
            )
            return issues, statuses
        except subprocess.TimeoutExpired:
            statuses.append(AnalyzerStatus(name="javac", executed=False, status="error", message="javac timed out."))
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    else:
        statuses.append(
            AnalyzerStatus(
                name="javac",
                executed=False,
                status="unavailable",
                message="Java compiler (javac) is not installed on PATH. Running structural syntax checks instead.",
            )
        )

    # Heuristic fallback checks (missing semicolons, unbalanced braces)
    issues.extend(_check_balanced_delimiters(code, "Java"))
    for line_no, line in enumerate(code.splitlines(), start=1):
        s = line.strip()
        if not s or s.startswith(("//", "/*", "*", "import ", "package ", "@")):
            continue
        if re.match(r"^(System\.out\.|return\b|int\s+|String\s+|double\s+|boolean\s+|float\s+|long\s+)", s):
            if not s.endswith((";", "{", "}", ",", ":")):
                # Avoid flagging method signatures or control-flow headers
                if not re.match(r"^(public|private|protected|if|else|for|while|switch|try|catch)\b", s):
                    issues.append(
                        CodeIssue(
                            id=f"JAVA-SYN-{line_no}",
                            title="Possible missing semicolon",
                            category="Syntax Error",
                            severity="High",
                            line_number=line_no,
                            rule_id="MISSING_SEMICOLON",
                            tool="Java Static Rules",
                            description=f"Statement on line {line_no} does not appear to end with ';'.",
                            impact="Java requires semicolons to terminate statements.",
                            recommendation="Add a trailing semicolon ';' if this is a complete statement.",
                            confidence="Medium",
                            verification="Confirmed static analysis",
                        )
                    )
    statuses.append(
        AnalyzerStatus(
            name="Java Static Rules",
            executed=True,
            status="executed",
            message=f"Structural checks completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    )
    return issues, statuses


def run_c_cpp_analyzer(code: str, is_cpp: bool = False) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    lang = "C++" if is_cpp else "C"
    compiler_candidates = ("g++", "clang++") if is_cpp else ("gcc", "clang")
    compiler_bin: Optional[str] = None
    compiler_name = compiler_candidates[0]
    for cand in compiler_candidates:
        found = shutil.which(cand)
        if found:
            compiler_bin = found
            compiler_name = cand
            break

    issues: List[CodeIssue] = []
    statuses: List[AnalyzerStatus] = []

    if compiler_bin:
        suffix = ".cpp" if is_cpp else ".c"
        path = _write_temp(code, suffix)
        try:
            proc = subprocess.run(
                [compiler_bin, "-fsyntax-only", "-Wall", "-Wextra", path],
                capture_output=True,
                text=True,
                timeout=20,
                shell=False,
            )
            err = (proc.stderr or "") + "\n" + (proc.stdout or "")
            idx = 1
            for match in re.finditer(r":(\d+):\d+:\s*(fatal error|error|warning):\s*(.+)", err):
                ln, kind, msg = int(match.group(1)), match.group(2), match.group(3).strip()
                issues.append(
                    CodeIssue(
                        id=f"{compiler_name.upper()}-{idx:03d}",
                        title=msg[:160],
                        category="Syntax Error" if "expected" in msg.lower() else ("Bug" if "error" in kind else "Code Quality"),
                        severity="Critical" if "error" in kind else "Medium",
                        line_number=ln,
                        rule_id=f"CC_{kind.upper().replace(' ', '_')}",
                        tool=compiler_name,
                        description=msg,
                        impact="Prevents compilation." if "error" in kind else "Compiler warning may signal undefined behavior.",
                        recommendation="Fix the issue flagged by the compiler.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1
            statuses.append(
                AnalyzerStatus(
                    name=compiler_name,
                    executed=True,
                    status="executed",
                    message=f"{compiler_name} -fsyntax-only completed with {len(issues)} diagnostic(s).",
                    findings_count=len(issues),
                )
            )
            return issues, statuses
        except subprocess.TimeoutExpired:
            statuses.append(AnalyzerStatus(name=compiler_name, executed=False, status="error", message=f"{compiler_name} timed out."))
        finally:
            if os.path.exists(path):
                os.unlink(path)
    else:
        statuses.append(
            AnalyzerStatus(
                name=compiler_name,
                executed=False,
                status="unavailable",
                message=f"Neither {'g++/clang++' if is_cpp else 'gcc/clang'} is installed on PATH. Running structural & safety checks instead.",
            )
        )

    issues.extend(_check_balanced_delimiters(code, lang))
    unsafe_funcs = [
        (r"\bgets\s*\(", "C-SEC-001", "Unsafe function gets() risks buffer overflow", "Critical", "Replace gets() with fgets()."),
        (r"\bstrcpy\s*\(", "C-SEC-002", "Unbounded strcpy() risks buffer overflow", "High", "Replace strcpy() with strncpy() or snprintf()."),
        (r"\bsprintf\s*\(", "C-SEC-003", "Unbounded sprintf() risks buffer overflow", "High", "Replace sprintf() with snprintf()."),
        (r"\bsystem\s*\(", "C-SEC-004", "system() call risks command injection", "High", "Avoid system() with untrusted strings; use execve/posix_spawn safely."),
    ]
    for line_no, line in enumerate(code.splitlines(), start=1):
        s = line.strip()
        if s.startswith(("//", "/*", "*", "#")):
            continue
        for pat, rule_id, title, sev, rec in unsafe_funcs:
            if re.search(pat, s):
                issues.append(
                    CodeIssue(
                        id=f"{rule_id}-{line_no}",
                        title=title,
                        category="Security",
                        severity=sev,
                        line_number=line_no,
                        rule_id=rule_id,
                        tool=f"{lang} Static Rules",
                        description=f"Detected call matching unsafe {lang} function pattern.",
                        impact="Potential memory corruption or command injection vulnerability.",
                        recommendation=rec,
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
        if re.match(r"^(printf|scanf|std::cout|cout|cerr|return)\b", s) and not s.endswith((";", "{", "}", "\\")):
            issues.append(
                CodeIssue(
                    id=f"C-SYN-{line_no}",
                    title="Possible missing semicolon",
                    category="Syntax Error",
                    severity="High",
                    line_number=line_no,
                    rule_id="MISSING_SEMICOLON",
                    tool=f"{lang} Static Rules",
                    description=f"Statement on line {line_no} appears to be missing a terminating semicolon.",
                    impact=f"{lang} requires ';' at the end of statements.",
                    recommendation="Add ';' at the end of the statement.",
                    confidence="Medium",
                    verification="Confirmed static analysis",
                )
            )

    if is_cpp:
        has_using_std = bool(re.search(r"\busing\s+namespace\s+std\s*;", code))
        std_symbols = re.compile(r"(?<!::)\b(cout|cin|cerr|clog|endl)\b")
        if not has_using_std:
            for line_no, line in enumerate(code.splitlines(), start=1):
                s = line.strip()
                if s.startswith(("//", "/*", "*", "#")):
                    continue
                m = std_symbols.search(line)
                if m and f"std::{m.group(1)}" not in line:
                    issues.append(
                        CodeIssue(
                            id=f"CPP-STD-{line_no}",
                            title=f"Unqualified identifier '{m.group(1)}' (missing std::)",
                            category="Bug",
                            severity="Critical",
                            line_number=line_no,
                            column_number=m.start(1) + 1,
                            rule_id="CPP_MISSING_STD",
                            tool="C++ Static Rules",
                            description=f"'{m.group(1)}' belongs to the std namespace, which is not imported in this file.",
                            impact="Fails to compile with 'was not declared in this scope'.",
                            recommendation=f"Use 'std::{m.group(1)}' (recommended) or add 'using namespace std;'.",
                            confidence="High",
                            verification="Confirmed static analysis",
                        )
                    )

    statuses.append(
        AnalyzerStatus(
            name=f"{lang} Static Rules",
            executed=True,
            status="executed",
            message=f"Structural and unsafe-function checks completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    )
    return issues, statuses


class _HTMLValidator(HTMLParser):
    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self):
        super().__init__()
        self.stack: List[Tuple[str, int]] = []
        self.issues: List[CodeIssue] = []
        self.ids: set[str] = set()
        self.idx = 1

    def handle_starttag(self, tag: str, attrs):
        ln = self.getpos()[0]
        attr_dict = dict(attrs)
        if tag == "img" and "alt" not in attr_dict:
            self.issues.append(
                CodeIssue(
                    id=f"HTML-{self.idx:03d}",
                    title="<img> element missing 'alt' attribute",
                    category="Code Quality",
                    severity="Low",
                    line_number=ln,
                    rule_id="IMG_ALT_MISSING",
                    tool="HTML Parser",
                    description="Images without alt text hurt accessibility and screen-reader users.",
                    impact="Reduced accessibility and broken-image context.",
                    recommendation="Add a descriptive alt=\"...\" attribute (or alt=\"\" if decorative).",
                    confidence="High",
                    verification="Confirmed static analysis",
                )
            )
            self.idx += 1
        elem_id = attr_dict.get("id")
        if elem_id:
            if elem_id in self.ids:
                self.issues.append(
                    CodeIssue(
                        id=f"HTML-{self.idx:03d}",
                        title=f"Duplicate element id '{elem_id}'",
                        category="Bug",
                        severity="Medium",
                        line_number=ln,
                        rule_id="DUPLICATE_ID",
                        tool="HTML Parser",
                        description=f"Element id '{elem_id}' appears more than once in the document.",
                        impact="Breaks DOM selection, labels, and accessibility relationships.",
                        recommendation="Ensure every HTML id attribute is unique within the page.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                self.idx += 1
            self.ids.add(elem_id)

        if tag.lower() not in self.VOID_TAGS:
            self.stack.append((tag.lower(), ln))

    def handle_endtag(self, tag: str):
        t = tag.lower()
        ln = self.getpos()[0]
        if t in self.VOID_TAGS:
            return
        if not self.stack:
            self.issues.append(
                CodeIssue(
                    id=f"HTML-{self.idx:03d}",
                    title=f"Unexpected closing tag </{t}>",
                    category="Syntax Error",
                    severity="High",
                    line_number=ln,
                    rule_id="UNEXPECTED_CLOSING_TAG",
                    tool="HTML Parser",
                    description=f"Closing tag </{t}> has no matching opening tag.",
                    impact="May break DOM nesting and page layout.",
                    recommendation=f"Remove </{t}> or add its missing opening tag.",
                    confidence="High",
                    verification="Confirmed static analysis",
                )
            )
            self.idx += 1
            return
        if self.stack[-1][0] == t:
            self.stack.pop()
        else:
            # Check if tag exists deeper in stack (means inner tag was unclosed)
            open_tags = [name for name, _ in self.stack]
            if t in open_tags:
                while self.stack and self.stack[-1][0] != t:
                    unclosed, open_ln = self.stack.pop()
                    self.issues.append(
                        CodeIssue(
                            id=f"HTML-{self.idx:03d}",
                            title=f"Unclosed HTML tag <{unclosed}>",
                            category="Syntax Error",
                            severity="High",
                            line_number=open_ln,
                            rule_id="UNCLOSED_TAG",
                            tool="HTML Parser",
                            description=f"<{unclosed}> opened on line {open_ln} was not closed before </{t}> on line {ln}.",
                            impact="Causes malformed DOM hierarchy.",
                            recommendation=f"Close <{unclosed}> properly before </{t}>.",
                            confidence="High",
                            verification="Confirmed static analysis",
                        )
                    )
                    self.idx += 1
                if self.stack:
                    self.stack.pop()
            else:
                self.issues.append(
                    CodeIssue(
                        id=f"HTML-{self.idx:03d}",
                        title=f"Mismatched closing tag </{t}>",
                        category="Syntax Error",
                        severity="High",
                        line_number=ln,
                        rule_id="MISMATCHED_TAG",
                        tool="HTML Parser",
                        description=f"Found </{t}> on line {ln}, expected </{self.stack[-1][0]}>.",
                        impact="Malformed markup may render unpredictably across browsers.",
                        recommendation="Match opening and closing HTML tag names in proper nesting order.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                self.idx += 1


def run_html_analyzer(code: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    parser = _HTMLValidator()
    parser.feed(code)
    for tag, open_ln in parser.stack:
        parser.issues.append(
            CodeIssue(
                id=f"HTML-{parser.idx:03d}",
                title=f"Unclosed HTML tag <{tag}>",
                category="Syntax Error",
                severity="High",
                line_number=open_ln,
                rule_id="UNCLOSED_TAG",
                tool="HTML Parser",
                description=f"Element <{tag}> opened on line {open_ln} is never closed.",
                impact="Malformed HTML document structure.",
                recommendation=f"Add a closing </{tag}> tag.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        )
        parser.idx += 1

    if "<html" in code.lower() and "<!doctype html" not in code.lower():
        parser.issues.append(
            CodeIssue(
                id=f"HTML-{parser.idx:03d}",
                title="Missing <!DOCTYPE html> declaration",
                category="Code Quality",
                severity="Low",
                line_number=1,
                rule_id="MISSING_DOCTYPE",
                tool="HTML Parser",
                description="Full HTML documents should begin with <!DOCTYPE html> to trigger standards mode.",
                impact="Browsers may fall back to quirks mode layout.",
                recommendation="Add <!DOCTYPE html> at line 1.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        )

    return parser.issues, [
        AnalyzerStatus(
            name="HTML Structural Parser",
            executed=True,
            status="executed",
            message=f"HTML parser completed with {len(parser.issues)} finding(s).",
            findings_count=len(parser.issues),
        )
    ]


def run_css_analyzer(code: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    issues = _check_balanced_delimiters(code, "CSS")
    idx = len(issues) + 1
    inside_block = False
    for line_no, line in enumerate(code.splitlines(), start=1):
        s = line.strip()
        if not s or s.startswith("/*") or s.startswith("*"):
            continue
        if "{" in s:
            inside_block = True
        if inside_block and ":" in s and not s.startswith("@") and not s.endswith(("{", "}", ";", ",", "*/")):
            # Ignore pseudo selectors like `a:hover {` already handled
            if re.match(r"^[a-z-]+\s*:\s*[^;{}]+$", s, re.IGNORECASE):
                issues.append(
                    CodeIssue(
                        id=f"CSS-{idx:03d}",
                        title="CSS declaration missing trailing semicolon",
                        category="Syntax Error",
                        severity="High",
                        line_number=line_no,
                        rule_id="CSS_MISSING_SEMICOLON",
                        tool="CSS Syntax Checker",
                        description=f"Property declaration '{s}' is missing ';'.",
                        impact="Subsequent CSS declarations in the same block may be ignored by browsers.",
                        recommendation="Add a semicolon ';' at the end of the declaration.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                idx += 1
        if "}" in s:
            inside_block = False

    return issues, [
        AnalyzerStatus(
            name="CSS Syntax Checker",
            executed=True,
            status="executed",
            message=f"CSS structural check completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    ]


def run_json_analyzer(code: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    try:
        json.loads(code)
        return [], [
            AnalyzerStatus(name="JSON Parser", executed=True, status="executed", message="Valid JSON syntax.", findings_count=0)
        ]
    except json.JSONDecodeError as exc:
        issue = CodeIssue(
            id="JSON-001",
            title=f"Invalid JSON: {exc.msg}",
            category="Syntax Error",
            severity="Critical",
            line_number=exc.lineno or 1,
            rule_id="JSON_SYNTAX_ERROR",
            tool="JSON Parser",
            description=f"JSON parsing failed at line {exc.lineno}, column {exc.colno}: {exc.msg}.",
            impact="Consumers calling json.loads / JSON.parse will throw an exception.",
            recommendation="Fix trailing commas, missing quotes, or mismatched braces.",
            confidence="High",
            verification="Confirmed static analysis",
        )
        return [issue], [
            AnalyzerStatus(name="JSON Parser", executed=True, status="executed", message="JSON syntax error detected.", findings_count=1)
        ]


def run_yaml_analyzer(code: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    try:
        yaml.safe_load(code)
        return [], [
            AnalyzerStatus(name="PyYAML Parser", executed=True, status="executed", message="Valid YAML syntax.", findings_count=0)
        ]
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        ln = (mark.line + 1) if mark is not None else 1
        issue = CodeIssue(
            id="YAML-001",
            title="Invalid YAML syntax",
            category="Syntax Error",
            severity="Critical",
            line_number=ln,
            rule_id="YAML_SYNTAX_ERROR",
            tool="PyYAML Parser",
            description=str(exc)[:400],
            impact="Configuration parsers will fail to load this YAML document.",
            recommendation="Check indentation (spaces, not tabs) and colon/quote formatting.",
            confidence="High",
            verification="Confirmed static analysis",
        )
        return [issue], [
            AnalyzerStatus(name="PyYAML Parser", executed=True, status="executed", message="YAML syntax error detected.", findings_count=1)
        ]


def run_xml_analyzer(code: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    try:
        ET.fromstring(code)
        return [], [
            AnalyzerStatus(name="XML Parser", executed=True, status="executed", message="Well-formed XML.", findings_count=0)
        ]
    except ET.ParseError as exc:
        ln = exc.position[0] if getattr(exc, "position", None) else 1
        issue = CodeIssue(
            id="XML-001",
            title=f"XML Parse Error: {exc}",
            category="Syntax Error",
            severity="Critical",
            line_number=ln,
            rule_id="XML_SYNTAX_ERROR",
            tool="XML Parser",
            description=f"XML document is not well-formed: {exc}.",
            impact="XML parsers will reject this document.",
            recommendation="Ensure all tags are properly closed and special characters escaped.",
            confidence="High",
            verification="Confirmed static analysis",
        )
        return [issue], [
            AnalyzerStatus(name="XML Parser", executed=True, status="executed", message="XML syntax error detected.", findings_count=1)
        ]


def run_sql_analyzer(code: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    """Lightweight SQL syntax and safety check (no database execution)."""
    issues: List[CodeIssue] = []
    idx = 1
    upper = code.upper()
    if code.count("'") % 2 != 0:
        issues.append(
            CodeIssue(
                id=f"SQL-{idx:03d}",
                title="Unclosed single quote in SQL query",
                category="Syntax Error",
                severity="Critical",
                line_number=1,
                rule_id="SQL_UNCLOSED_QUOTE",
                tool="SQL Static Rules",
                description="Found an odd number of single-quote characters in the SQL statement.",
                impact="Causes a SQL syntax error when executed.",
                recommendation="Close the string literal with a matching single quote.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        )
        idx += 1
    if re.search(r"\bDELETE\s+FROM\s+\w+\s*;?\s*$", upper) and "WHERE" not in upper:
        issues.append(
            CodeIssue(
                id=f"SQL-{idx:03d}",
                title="DELETE statement missing WHERE clause",
                category="Security",
                severity="High",
                line_number=1,
                rule_id="SQL_UNBOUNDED_DELETE",
                tool="SQL Static Rules",
                description="DELETE FROM without a WHERE clause deletes every row in the table.",
                impact="Unintended total data loss.",
                recommendation="Add a restrictive WHERE clause before running DELETE.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        )
        idx += 1
    if re.search(r"\bUPDATE\s+\w+\s+SET\b", upper) and "WHERE" not in upper:
        issues.append(
            CodeIssue(
                id=f"SQL-{idx:03d}",
                title="UPDATE statement missing WHERE clause",
                category="Bug",
                severity="High",
                line_number=1,
                rule_id="SQL_UNBOUNDED_UPDATE",
                tool="SQL Static Rules",
                description="UPDATE without a WHERE clause modifies every row in the table.",
                impact="May corrupt unintended records.",
                recommendation="Add a WHERE clause to scope the update.",
                confidence="High",
                verification="Confirmed static analysis",
            )
        )
        idx += 1
    if re.search(r"\bSELECT\s+\*\s+FROM\b", upper):
        issues.append(
            CodeIssue(
                id=f"SQL-{idx:03d}",
                title="Avoid SELECT * in production queries",
                category="Performance",
                severity="Low",
                line_number=1,
                rule_id="SQL_SELECT_STAR",
                tool="SQL Static Rules",
                description="SELECT * fetches all columns even when only a subset is needed.",
                impact="Increases I/O, network payload, and fragility if table schemas change.",
                recommendation="Explicitly list required column names.",
                confidence="Medium",
                verification="Confirmed static analysis",
            )
        )

    return issues, [
        AnalyzerStatus(
            name="SQL Static Rules",
            executed=True,
            status="executed",
            message=f"SQL static check completed with {len(issues)} finding(s).",
            findings_count=len(issues),
        )
    ]


def run_generic_syntax_tool(code: str, language: str) -> Tuple[List[CodeIssue], List[AnalyzerStatus]]:
    """Run safe syntax-only CLI checks when installed (php -l, bash -n, ruby -c) plus brace checks."""
    issues: List[CodeIssue] = []
    statuses: List[AnalyzerStatus] = []

    cmd_map = {
        "PHP": ("php", ["-l"], ".php"),
        "Shell": ("bash", ["-n"], ".sh"),
        "Bash": ("bash", ["-n"], ".sh"),
        "Ruby": ("ruby", ["-c"], ".rb"),
    }

    if language in cmd_map:
        tool, flags, suffix = cmd_map[language]
        binary = shutil.which(tool)
        if binary:
            path = _write_temp(code, suffix)
            try:
                proc = subprocess.run([binary, *flags, path], capture_output=True, text=True, timeout=15, shell=False)
                if proc.returncode == 0:
                    statuses.append(AnalyzerStatus(name=f"{tool} syntax check", executed=True, status="executed", message="Syntax valid.", findings_count=0))
                    return issues, statuses
                out = (proc.stderr or proc.stdout or "").strip()
                ln_match = re.search(r"line\s+(\d+)", out, re.IGNORECASE)
                ln = int(ln_match.group(1)) if ln_match else None
                issues.append(
                    CodeIssue(
                        id=f"{tool.upper()}-001",
                        title=f"{language} syntax error",
                        category="Syntax Error",
                        severity="Critical",
                        line_number=ln,
                        rule_id=f"{tool.upper()}_SYNTAX",
                        tool=f"{tool} syntax check",
                        description=out[:500],
                        impact="Prevents execution due to syntax error.",
                        recommendation="Fix the syntax error reported at the highlighted line.",
                        confidence="High",
                        verification="Confirmed static analysis",
                    )
                )
                statuses.append(AnalyzerStatus(name=f"{tool} syntax check", executed=True, status="executed", message="Syntax error detected.", findings_count=1))
                return issues, statuses
            finally:
                if os.path.exists(path):
                    os.unlink(path)
        else:
            statuses.append(AnalyzerStatus(name=f"{tool} syntax check", executed=False, status="unavailable", message=f"{tool} is not installed on PATH."))
    else:
        statuses.append(
            AnalyzerStatus(
                name=f"{language} Compiler/Linter",
                executed=False,
                status="unsupported",
                message=f"No native compiler or linter installed for {language}. Running structural delimiter checks and AI review when configured.",
            )
        )

    if language not in {"SQL", "YAML"}:
        bal = _check_balanced_delimiters(code, language)
        issues.extend(bal)
        if bal:
            statuses.append(
                AnalyzerStatus(
                    name=f"{language} Structural Check",
                    executed=True,
                    status="executed",
                    message=f"Delimiter check found {len(bal)} syntax issue(s).",
                    findings_count=len(bal),
                )
            )
    return issues, statuses
