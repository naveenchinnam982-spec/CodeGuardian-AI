import ast
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import yaml

# Canonical extension -> language mapping (25 languages/formats)
EXTENSION_MAP: Dict[str, str] = {
    ".py": "Python",
    ".pyw": "Python",
    ".java": "Java",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".hxx": "C++",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".jsx": "JSX",
    ".tsx": "TSX",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".php": "PHP",
    ".go": "Go",
    ".rs": "Rust",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".swift": "Swift",
    ".cs": "C#",
    ".rb": "Ruby",
    ".sql": "SQL",
    ".dart": "Dart",
    ".sh": "Shell",
    ".bash": "Bash",
    ".zsh": "Shell",
    ".ps1": "PowerShell",
    ".psm1": "PowerShell",
    ".psd1": "PowerShell",
    ".r": "R",
    ".scala": "Scala",
    ".sc": "Scala",
    ".pl": "Perl",
    ".pm": "Perl",
    ".lua": "Lua",
    ".m": "MATLAB",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".xml": "XML",
    ".svg": "XML",
    ".vue": "Vue",
}

LANGUAGE_TO_EXT: Dict[str, str] = {
    "Python": ".py",
    "Java": ".java",
    "C": ".c",
    "C++": ".cpp",
    "JavaScript": ".js",
    "TypeScript": ".ts",
    "JSX": ".jsx",
    "TSX": ".tsx",
    "HTML": ".html",
    "CSS": ".css",
    "SCSS": ".scss",
    "PHP": ".php",
    "Go": ".go",
    "Rust": ".rs",
    "Kotlin": ".kt",
    "Swift": ".swift",
    "C#": ".cs",
    "Ruby": ".rb",
    "SQL": ".sql",
    "Dart": ".dart",
    "Shell": ".sh",
    "Bash": ".sh",
    "PowerShell": ".ps1",
    "R": ".R",
    "Scala": ".scala",
    "Perl": ".pl",
    "Lua": ".lua",
    "MATLAB": ".m",
    "Angular TypeScript": ".component.ts",
    "JSON": ".json",
    "YAML": ".yaml",
    "XML": ".xml",
    "Vue": ".vue",
    "React": ".jsx",
}

LANGUAGE_TO_MONACO: Dict[str, str] = {
    "Python": "python",
    "Java": "java",
    "C": "c",
    "C++": "cpp",
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "JSX": "javascript",
    "TSX": "typescript",
    "React": "javascript",
    "HTML": "html",
    "CSS": "css",
    "SCSS": "scss",
    "PHP": "php",
    "Go": "go",
    "Rust": "rust",
    "Kotlin": "kotlin",
    "Swift": "swift",
    "C#": "csharp",
    "Ruby": "ruby",
    "SQL": "sql",
    "Dart": "dart",
    "Shell": "shell",
    "Bash": "shell",
    "PowerShell": "powershell",
    "R": "r",
    "Scala": "scala",
    "Perl": "perl",
    "Lua": "lua",
    "MATLAB": "plaintext",
    "Angular TypeScript": "typescript",
    "JSON": "json",
    "SQL": "sql",
    "Dart": "dart",
    "Shell": "shell",
    "JSON": "json",
    "YAML": "yaml",
    "XML": "xml",
    "Vue": "html",
}

ALL_DETECTABLE_LANGUAGES = [
    "Python",
    "Java",
    "C",
    "C++",
    "JavaScript",
    "TypeScript",
    "HTML",
    "CSS",
    "SCSS",
    "PHP",
    "Go",
    "Rust",
    "Kotlin",
    "Swift",
    "C#",
    "Ruby",
    "SQL",
    "Dart",
    "Shell",
    "Bash",
    "PowerShell",
    "R",
    "Scala",
    "Perl",
    "Lua",
    "MATLAB",
    "JSON",
    "YAML",
    "XML",
    "JSX",
    "TSX",
    "Vue",
    "Angular TypeScript",
    "React",
]

SHEBANG_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"^#!.*\bpython3?\b", re.IGNORECASE), "Python"),
    (re.compile(r"^#!.*\b(bash|sh|zsh|ksh|dash)\b", re.IGNORECASE), "Shell"),
    (re.compile(r"^#!.*\bnode\b", re.IGNORECASE), "JavaScript"),
    (re.compile(r"^#!.*\bruby\b", re.IGNORECASE), "Ruby"),
    (re.compile(r"^#!.*\bphp\b", re.IGNORECASE), "PHP"),
]

# Weighted syntax heuristics: (regex, weight)
SYNTAX_RULES: Dict[str, List[Tuple[re.Pattern, float]]] = {
    "Python": [
        (re.compile(r"(?m)^\s*def\s+[A-Za-z_]\w*\s*\([^)]*\)\s*:"), 32),
        (re.compile(r"(?m)^\s*(?:async\s+)?def\s+[A-Za-z_]\w*\s*\("), 28),
        (re.compile(r"(?m)^\s*async\s+def\s+[A-Za-z_]\w*\s*\("), 32),
        (re.compile(r"(?m)^\s*class\s+[A-Za-z_]\w*(?:\s*\([^)]*\))?\s*:"), 24),
        (re.compile(r"(?m)^\s*from\s+[A-Za-z_][\w.]*\s+import\s+"), 28),
        (re.compile(r"(?m)^\s*import\s+[A-Za-z_][\w.]*(?:\s+as\s+\w+)?\s*$"), 18),
        (re.compile(r"\bif\s+__name__\s*==\s*['\"]__main__['\"]\s*:"), 40),
        (re.compile(r"(?m)^\s*elif\s+.+:"), 28),
        (re.compile(r"(?m)^\s*except(?:\s+[A-Za-z_]\w*)?\s*:"), 26),
        (re.compile(r"\bprint\s*\("), 14),
        (re.compile(r"(?m)^\s*print\s*\([^;\n]*\)\s*$"), 24),
        (re.compile(r"(?m)^\s*[A-Za-z_]\w*\s*=\s*[^=\n]+\n[\s\S]*\bprint\s*\("), 18),
        (re.compile(r"\b(True|False|None)\b"), 10),
        (re.compile(r"(?m)^\s*@\w+"), 8),
        (re.compile(r"\bself\.\w+"), 16),
    ],
    "Java": [
        (re.compile(r"\bpublic\s+static\s+void\s+main\s*\(\s*String\s*(?:\[\]|\.\.\.)"), 48),
        (re.compile(r"\bSystem\.out\.print(?:ln|f)?\s*\("), 38),
        (re.compile(r"(?m)^\s*package\s+[a-z][\w.]*\s*;"), 28),
        (re.compile(r"(?m)^\s*import\s+java(?:x)?\.[\w.*]+\s*;"), 38),
        (re.compile(r"\b(public|private|protected)\s+class\s+[A-Z]\w*"), 28),
        (re.compile(r"\b(public|private|protected)\s+(?:static\s+)?(?:void|int|String|boolean|double|long|List|Map)\s+\w+\s*\("), 24),
        (re.compile(r"\bArrayList<|HashMap<|LinkedList<"), 24),
        (re.compile(r"@Override\b"), 24),
        (re.compile(r"\bthrows\s+[A-Z]\w*Exception\b"), 24),
    ],
    "C": [
        (re.compile(r"(?m)^\s*#\s*include\s*<\s*(?:stdio|stdlib|string|math|stdint|stdbool|unistd|ctype)\.h\s*>"), 46),
        (re.compile(r"(?m)^\s*#\s*include\s*<[^>]+>\s*$"), 22),
        (re.compile(r"\bprintf\s*\("), 26),
        (re.compile(r"\bscanf\s*\("), 26),
        (re.compile(r"\b(malloc|calloc|realloc|free)\s*\("), 28),
        (re.compile(r"\bint\s+main\s*\(\s*(?:void|int\s+\w+[^)]*)?\s*\)"), 26),
        (re.compile(r"\btypedef\s+struct\b"), 30),
        (re.compile(r"\bstruct\s+[A-Za-z_]\w*\s*\{"), 18),
        (re.compile(r"\breturn\s+0\s*;"), 12),
    ],
    "C++": [
        (re.compile(r"(?m)^\s*#\s*include\s*<\s*(?:iostream|vector|string|map|unordered_map|algorithm|memory|set|queue|sstream|fstream)\s*>"), 52),
        (re.compile(r"\bstd::\w+"), 36),
        (re.compile(r"\busing\s+namespace\s+std\s*;"), 46),
        (re.compile(r"\b(cout|cin|cerr)\s*(?:<<|>>)"), 38),
        (re.compile(r"\btemplate\s*<"), 26),
        (re.compile(r"\bnullptr\b"), 18),
        (re.compile(r"\b(unique_ptr|shared_ptr|make_shared|make_unique)\b"), 30),
        (re.compile(r"\bclass\s+\w+\s*\{[\s\S]*\b(public|private|protected)\s*:"), 32),
        (re.compile(r"\bint\s+main\s*\("), 14),
    ],
    "C#": [
        (re.compile(r"(?m)^\s*using\s+System(?:\.[\w]+)*\s*;"), 46),
        (re.compile(r"\bConsole\.Write(?:Line)?\s*\("), 44),
        (re.compile(r"(?m)^\s*namespace\s+[A-Z][\w.]*"), 28),
        (re.compile(r"\bstatic\s+void\s+Main\s*\(\s*string\s*\[\]"), 44),
        (re.compile(r"\{\s*get\s*;\s*(?:private\s+)?set\s*;\s*\}"), 36),
        (re.compile(r"\basync\s+Task(?:<[^>]+>)?\b"), 30),
        (re.compile(r"\bvar\s+\w+\s*=\s*new\b"), 14),
    ],
    "JavaScript": [
        (re.compile(r"\bconsole\.(log|error|warn|info)\s*\("), 26),
        (re.compile(r"\b(const|let|var)\s+[A-Za-z_$]\w*\s*="), 18),
        (re.compile(r"\bfunction\s+[A-Za-z_$]\w*\s*\("), 20),
        (re.compile(r"=>\s*\{"), 18),
        (re.compile(r"\bmodule\.exports\b|\brequire\s*\(['\"]"), 30),
        (re.compile(r"\bdocument\.(getElementById|querySelector|createElement)\b"), 32),
        (re.compile(r"\bwindow\.\w+"), 18),
        (re.compile(r"\b(async\s+function|await\s+\w+|Promise\.(all|resolve|reject))"), 18),
        (re.compile(r"==="), 14),
    ],
    "TypeScript": [
        (re.compile(r"\binterface\s+[A-Z]\w*\s*(?:extends\s+[^{]+)?\{"), 34),
        (re.compile(r"(?m)^\s*(?:export\s+)?type\s+[A-Z]\w*\s*="), 30),
        (re.compile(r":\s*(string|number|boolean|any|unknown|void|never)\b(?:\[\])?"), 28),
        (re.compile(r"\)\s*:\s*(Promise<|string|number|boolean|void|never|[A-Z]\w*)"), 26),
        (re.compile(r"\b(readonly|keyof|Record<|Partial<|Pick<|Omit<)\b"), 28),
        (re.compile(r"\benum\s+[A-Z]\w*\s*\{"), 24),
        (re.compile(r"\bas\s+(const|string|number|unknown|any)\b"), 18),
    ],
    "JSX": [
        (re.compile(r"return\s*\(\s*<[A-Za-z][\w.]*"), 34),
        (re.compile(r"\bclassName\s*="), 34),
        (re.compile(r"from\s+['\"]react['\"]"), 36),
        (re.compile(r"\buse(?:State|Effect|Memo|Callback|Ref|Context)\s*\("), 30),
        (re.compile(r"<>[\s\S]*?</>"), 28),
        (re.compile(r"\bonClick=\{"), 24),
    ],
    "TSX": [
        (re.compile(r":\s*(?:React\.)?(?:FC|ReactNode|JSX\.Element|FormEvent|ChangeEvent|MouseEvent)\b"), 44),
        (re.compile(r"\buseState<[^>]+>\("), 40),
        (re.compile(r"\binterface\s+\w*Props\b"), 38),
    ],
    "HTML": [
        (re.compile(r"<!DOCTYPE\s+html>", re.IGNORECASE), 55),
        (re.compile(r"<html[\s>]", re.IGNORECASE), 36),
        (re.compile(r"<head[\s>]|<body[\s>]", re.IGNORECASE), 30),
        (re.compile(r"<(div|span|section|header|footer|main|nav|p|h[1-6]|form|input|button|table|ul|li|a|img)\b", re.IGNORECASE), 16),
        (re.compile(r"</(div|span|html|body|head|form|button|section|p)>", re.IGNORECASE), 16),
    ],
    "CSS": [
        (re.compile(r"(?m)^[.#*a-zA-Z][\w\s.,#:>\[\]=\"'~+*-]*\{\s*(?:[\w-]+\s*:\s*[^;{}]+;?\s*)+\}"), 38),
        (re.compile(r"(?m)@(media|keyframes|import|supports|layer)\b"), 32),
        (re.compile(r"\b(background-color|font-size|display|flex-direction|justify-content|align-items|border-radius|margin-top|padding-left|grid-template-columns|box-shadow)\s*:"), 28),
        (re.compile(r":root\s*\{"), 30),
        (re.compile(r"--[\w-]+\s*:"), 16),
    ],
    "PHP": [
        (re.compile(r"<\?php\b", re.IGNORECASE), 60),
        (re.compile(r"<\?="), 34),
        (re.compile(r"\$[a-zA-Z_]\w*\s*="), 22),
        (re.compile(r"\becho\s+['\"$]"), 22),
        (re.compile(r"->\w+\("), 14),
        (re.compile(r"\b\$_(GET|POST|SERVER|SESSION|REQUEST|COOKIE)\b"), 40),
    ],
    "Go": [
        (re.compile(r"(?m)^\s*package\s+[a-z]\w*\s*$"), 42),
        (re.compile(r"\bfmt\.Print(?:ln|f)?\s*\("), 44),
        (re.compile(r"(?m)^\s*func\s+(?:\([^)]*\)\s*)?[A-Za-z_]\w*\s*\("), 32),
        (re.compile(r"\b:=\s*"), 24),
        (re.compile(r"\bif\s+err\s*!=\s*nil\s*\{"), 42),
        (re.compile(r"(?m)^\s*import\s+\(\s*$"), 28),
        (re.compile(r"\bgo\s+func\s*\("), 32),
    ],
    "Rust": [
        (re.compile(r"(?m)^\s*(?:pub\s+)?(?:async\s+)?fn\s+[a-z_]\w*\s*\("), 34),
        (re.compile(r"\bprintln!\s*\("), 46),
        (re.compile(r"\blet\s+mut\s+\w+"), 36),
        (re.compile(r"\bmatch\s+\w+\s*\{"), 24),
        (re.compile(r"\bimpl(?:\s+<[^>]+>)?\s+[A-Z]\w*"), 34),
        (re.compile(r"\b(Option<|Result<|Vec<|Some\(|None\b|Ok\(|Err\()"), 28),
        (re.compile(r"(?m)^\s*use\s+std::"), 42),
    ],
    "Kotlin": [
        (re.compile(r"(?m)^\s*(?:suspend\s+)?fun\s+[A-Za-z_]\w*\s*\("), 36),
        (re.compile(r"\bval\s+\w+\s*(?::\s*[A-Z]\w*)?\s*="), 22),
        (re.compile(r"\bdata\s+class\s+[A-Z]\w*"), 44),
        (re.compile(r"\bprintln\s*\("), 20),
        (re.compile(r"\bfun\s+main\s*\("), 30),
        (re.compile(r"\bwhen\s*\([^)]*\)\s*\{"), 28),
    ],
    "Swift": [
        (re.compile(r"(?m)^\s*import\s+(Foundation|UIKit|SwiftUI|Combine)\b"), 48),
        (re.compile(r"(?m)^\s*(?:public\s+|private\s+)?func\s+\w+\s*\([^)]*\)\s*->"), 38),
        (re.compile(r"\bguard\s+let\b"), 44),
        (re.compile(r"\bif\s+let\b"), 24),
        (re.compile(r"\bstruct\s+[A-Z]\w*\s*:\s*View\b"), 46),
        (re.compile(r"\b(let|var)\s+\w+\s*:\s*(String|Int|Double|Bool)\b"), 20),
    ],
    "Ruby": [
        (re.compile(r"(?m)^\s*def\s+[a-z_]\w*(?:\([^)]*\))?\s*$"), 28),
        (re.compile(r"(?m)^\s*end\s*$"), 22),
        (re.compile(r"\bputs\s+['\"#a-zA-Z]"), 30),
        (re.compile(r"\battr_(?:accessor|reader|writer)\b"), 44),
        (re.compile(r"(?m)^\s*require\s+['\"]"), 22),
        (re.compile(r"\bdo\s*\|[^|]+\|"), 34),
        (re.compile(r"\belsif\b"), 28),
    ],
    "SQL": [
        (re.compile(r"(?i)\bSELECT\b[\s\S]+\bFROM\b"), 46),
        (re.compile(r"(?i)\bCREATE\s+(?:TABLE|INDEX|VIEW|DATABASE)\b"), 46),
        (re.compile(r"(?i)\bINSERT\s+INTO\b"), 42),
        (re.compile(r"(?i)\bUPDATE\s+\w+\s+SET\b"), 42),
        (re.compile(r"(?i)\bDELETE\s+FROM\b"), 42),
        (re.compile(r"(?i)\b(WHERE|GROUP\s+BY|ORDER\s+BY|INNER\s+JOIN|LEFT\s+JOIN|PRIMARY\s+KEY|FOREIGN\s+KEY)\b"), 18),
    ],
    "Dart": [
        (re.compile(r"(?m)^\s*import\s+['\"]package:flutter/"), 56),
        (re.compile(r"(?m)^\s*import\s+['\"]dart:"), 50),
        (re.compile(r"\b(StatelessWidget|StatefulWidget|Widget\s+build)\b"), 48),
        (re.compile(r"\bvoid\s+main\s*\(\s*\)\s*\{"), 26),
        (re.compile(r"\bfinal\s+\w+\s*="), 12),
    ],
    "Shell": [
        (re.compile(r"(?m)^\s*#!/.*(?:bash|sh|zsh)\b"), 60),
        (re.compile(r"(?m)^\s*(?:fi|done|esac)\s*$"), 30),
        (re.compile(r"\bif\s+\[\[?\s+.*\]\]?\s*;?\s*then\b"), 38),
        (re.compile(r"(?m)^\s*(export|source|chmod|mkdir|grep|awk|sed|curl|apt-get)\s+"), 22),
        (re.compile(r"\$\{?[A-Za-z_]\w*\}?"), 14),
        (re.compile(r"(?m)^\s*echo\s+"), 14),
    ],
    "Vue": [
        (re.compile(r"<template[\s>][\s\S]*</template>", re.IGNORECASE), 45),
        (re.compile(r"<script(?:\s+setup)?(?:\s+lang=['\"]ts['\"])?[\s>]", re.IGNORECASE), 32),
        (re.compile(r"\b(v-if|v-for|v-model|@click|defineProps|defineEmits)\b"), 28),
    ],
    "JSON": [
        (re.compile(r'^\s*[\{\[]\s*"[^"]+"\s*:'), 32),
    ],
    "YAML": [
        (re.compile(r"(?m)^[A-Za-z_][\w-]*:\s*(?:[^\n]*)$"), 12),
        (re.compile(r"(?m)^---\s*$"), 24),
        (re.compile(r"(?m)^\s+-\s+\w+"), 10),
    ],
    "XML": [
        (re.compile(r"^\s*<\?xml\b", re.IGNORECASE), 58),
        (re.compile(r"<([A-Za-z_][\w:.-]*)(?:\s+[^>]*)?>[\s\S]*</\1>", re.IGNORECASE), 22),
    ],
    "SCSS": [
        (re.compile(r"\$[a-zA-Z_][\w-]*\s*:"), 38),
        (re.compile(r"@(mixin|include|extend|use|forward)\b"), 46),
        (re.compile(r"&[:.\w-]+\s*\{"), 34),
    ],
    "Angular TypeScript": [
        (re.compile(r"from\s+['\"]@angular/core['\"]"), 60),
        (re.compile(r"@(Component|Injectable|NgModule|Directive|Pipe)\s*\("), 56),
    ],
    "Bash": [
        (re.compile(r"(?m)^\s*#!/.*\bbash\b"), 72),
        (re.compile(r"\[\[\s+.+\s+\]\]"), 34),
        (re.compile(r"\bdeclare\s+-[a-zA-Z]+\b|\blocal\s+\w+="), 32),
    ],
    "PowerShell": [
        (re.compile(r"\b(Write-Host|Write-Output|Get-ChildItem|Get-Content|Invoke-RestMethod|Set-Location)\b"), 48),
        (re.compile(r"\$[A-Za-z_]\w*\s*="), 18),
        (re.compile(r"\b(param\s*\(|foreach\s*\(\$|-(?:eq|ne|gt|lt|match|like)\b)"), 38),
    ],
    "R": [
        (re.compile(r"<-"), 30),
        (re.compile(r"\b(library|require)\s*\([A-Za-z\"']"), 28),
        (re.compile(r"\b(data\.frame|ggplot|tibble|mutate|summarise|c\([^)]+,)\b"), 34),
    ],
    "Scala": [
        (re.compile(r"(?m)^\s*(?:object|trait|case\s+class)\s+[A-Z]\w*"), 44),
        (re.compile(r"\bdef\s+main\s*\(\s*args\s*:\s*Array\[String\]"), 56),
        (re.compile(r"\b(println|val\s+\w+\s*:|override\s+def)\b"), 22),
    ],
    "Perl": [
        (re.compile(r"(?m)^\s*use\s+(strict|warnings)\s*;"), 56),
        (re.compile(r"\bmy\s+[\$@%]\w+"), 44),
        (re.compile(r"(?m)^\s*#!/.*\bperl\b"), 70),
    ],
    "Lua": [
        (re.compile(r"(?m)^\s*local\s+function\s+\w+"), 44),
        (re.compile(r"\blocal\s+\w+\s*="), 26),
        (re.compile(r"\belseif\b[\s\S]+\bthen\b"), 34),
        (re.compile(r"(?m)^\s*end\s*$"), 16),
    ],
    "MATLAB": [
        (re.compile(r"\b(disp|fprintf|linspace|zeros|ones|meshgrid|subplot|xlabel|ylabel)\s*\("), 40),
        (re.compile(r"(?m)^\s*function\s+(?:\[[^\]]+\]|\w+)\s*=\s*\w+\s*\("), 46),
        (re.compile(r"(?m)^\s*%[^\n]+"), 14),
    ],
}

# Frameworks recognized alongside the primary language
FRAMEWORK_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("React", re.compile(r"from\s+['\"]react['\"]|\buse(?:State|Effect|Memo|Callback|Ref)\s*\(|\bReact\.")),
    ("Next.js", re.compile(r"from\s+['\"]next(?:/[\w-]+)?['\"]|export\s+(?:default\s+)?function\s+generateMetadata")),
    ("FastAPI", re.compile(r"\bfrom\s+fastapi\s+import\b|\bFastAPI\s*\(")),
    ("Flask", re.compile(r"\bfrom\s+flask\s+import\b|\bFlask\s*\(__name__\)")),
    ("Django", re.compile(r"\bfrom\s+django\b|\bmodels\.Model\b")),
    ("Express", re.compile(r"require\(['\"]express['\"]\)|from\s+['\"]express['\"]")),
    ("Spring Boot", re.compile(r"@SpringBootApplication|@RestController|org\.springframework")),
    ("Vue", re.compile(r"from\s+['\"]vue['\"]|<template[\s>]|defineComponent")),
    ("Flutter", re.compile(r"package:flutter/|StatelessWidget|StatefulWidget")),
    ("PyTorch", re.compile(r"\bimport\s+torch\b|\bnn\.Module\b")),
    ("Tailwind CSS", re.compile(r"@tailwind\s+(base|components|utilities)")),
]


@dataclass
class DetectionResult:
    language: str
    display_name: str
    recognized: bool
    confidence: int
    detection_method: str
    file_extension: Optional[str] = None
    monaco_language: str = "plaintext"
    frameworks: List[str] = field(default_factory=list)
    mixed_languages: List[str] = field(default_factory=list)
    is_valid_source_code: bool = True
    extension_conflict: bool = False
    conflict_message: Optional[str] = None
    reason: str = ""
    candidates: List[Dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "language": self.language,
            "display_name": self.display_name,
            "recognized": self.recognized,
            "confidence": self.confidence,
            "detection_method": self.detection_method,
            "file_extension": self.file_extension,
            "monaco_language": self.monaco_language,
            "frameworks": self.frameworks,
            "mixed_languages": self.mixed_languages,
            "is_valid_source_code": self.is_valid_source_code,
            "extension_conflict": self.extension_conflict,
            "conflict_message": self.conflict_message,
            "reason": self.reason,
            "candidates": self.candidates,
        }


def _extract_extension(filename: Optional[str]) -> Optional[str]:
    if not filename or "." not in filename:
        return None
    base = filename.replace("\\", "/").split("/")[-1]
    if base.startswith(".") and base.count(".") == 1:
        return None
    return base[base.rfind("."):].lower()


def _detect_mixed_languages(code: str, primary: str) -> List[str]:
    mixed: List[str] = []
    if primary == "Vue":
        mixed.append("Vue")
        if re.search(r"<template[\s>]", code, re.IGNORECASE):
            mixed.append("HTML")
        if re.search(r"<script[^>]*lang=['\"]ts['\"]", code, re.IGNORECASE):
            mixed.append("TypeScript")
        elif re.search(r"<script[\s>]", code, re.IGNORECASE):
            mixed.append("JavaScript")
        if re.search(r"<style[\s>]", code, re.IGNORECASE):
            mixed.append("CSS")
        return mixed

    if re.search(r"<\?php\b", code, re.IGNORECASE) and re.search(r"<(html|head|body|div|p|form|h[1-6])\b", code, re.IGNORECASE):
        return ["PHP", "HTML"]

    if primary == "HTML" or re.search(r"<!DOCTYPE\s+html>|<html[\s>]", code, re.IGNORECASE):
        langs = ["HTML"]
        if re.search(r"<script\b[^>]*>[\s\S]+?</script>", code, re.IGNORECASE):
            langs.append("JavaScript")
        if re.search(r"<style\b[^>]*>[\s\S]+?</style>", code, re.IGNORECASE):
            langs.append("CSS")
        if len(langs) > 1:
            return langs

    if primary == "TSX":
        return ["TSX", "TypeScript", "React"] if "react" in code.lower() or "className=" in code else ["TSX", "TypeScript"]
    if primary == "JSX":
        return ["JSX", "JavaScript", "React"] if "react" in code.lower() or "className=" in code else ["JSX", "JavaScript"]

    return mixed


def _looks_like_plain_prose(code: str) -> bool:
    stripped = code.strip()
    if len(stripped) < 12:
        return False
    # Check absence of typical code punctuation/tokens
    code_chars = sum(1 for ch in stripped if ch in "{}[]();=<>:/*&|#\\@`$")
    ratio = code_chars / max(len(stripped), 1)
    words = stripped.split()
    return ratio < 0.015 and len(words) >= 5 and "\n" not in stripped or (ratio < 0.01 and len(words) >= 10)


def detect_language(code: str, filename: Optional[str] = None) -> DetectionResult:
    """Automatically detect programming language using extension, shebang, parser, and syntax analysis."""
    ext = _extract_extension(filename)
    ext_lang = EXTENSION_MAP.get(ext) if ext else None

    stripped = (code or "").strip()
    if not stripped:
        return DetectionResult(
            language="Unknown",
            display_name="Language Not Recognized",
            recognized=False,
            confidence=0,
            detection_method="None",
            file_extension=ext,
            is_valid_source_code=False,
            reason="Input is empty. Paste source code or upload a file to detect its language.",
        )

    scores: Dict[str, float] = {lang: 0.0 for lang in SYNTAX_RULES}
    methods_hit: Dict[str, set] = {lang: set() for lang in SYNTAX_RULES}

    # 1. Shebang check
    first_line = stripped.splitlines()[0]
    shebang_lang: Optional[str] = None
    for pattern, lang in SHEBANG_PATTERNS:
        if pattern.search(first_line):
            shebang_lang = lang
            scores[lang] += 70
            methods_hit[lang].add("Shebang")
            break

    # 2. Strict parser checks (high-signal)
    if stripped.startswith(("{", "[")):
        try:
            json.loads(stripped)
            scores["JSON"] += 85
            methods_hit["JSON"].add("Parser Check")
        except json.JSONDecodeError:
            # Looks JSON-like with syntax error (double-quoted keys + braces)
            if re.search(r'"[^"]+"\s*:', stripped):
                scores["JSON"] += 38
                methods_hit["JSON"].add("Syntax Analysis")

    if stripped.startswith("<") and not re.search(r"<!DOCTYPE\s+html>|<html[\s>]|<template[\s>]|<\?php", stripped, re.IGNORECASE):
        try:
            ET.fromstring(stripped)
            scores["XML"] += 68
            methods_hit["XML"].add("Parser Check")
        except ET.ParseError:
            pass

    if not any(ch in stripped for ch in "{};") and re.search(r"(?m)^[A-Za-z_][\w-]*:\s+", stripped):
        # Avoid falsely tagging Python snippets (def/if/for/class:) as YAML
        if not re.search(r"(?m)^\s*(def|class|if|elif|else|for|while|try|except|import|from|return|print)\b", stripped):
            try:
                parsed_yaml = yaml.safe_load(stripped)
                if isinstance(parsed_yaml, (dict, list)):
                    scores["YAML"] += 52
                    methods_hit["YAML"].add("Parser Check")
            except yaml.YAMLError:
                scores["YAML"] += 20

    # Try Python ast.parse as a strong syntax signal only if Python-like tokens exist
    py_syntax_valid = False
    if re.search(r"\b(def|class|import|from|print|for|while|if|return)\b|=", stripped) and not stripped.startswith(("{", "[", "<")):
        try:
            ast.parse(stripped)
            py_syntax_valid = True
        except SyntaxError:
            py_syntax_valid = False

    # 3. Weighted regex syntax patterns
    for lang, rules in SYNTAX_RULES.items():
        for regex, weight in rules:
            if regex.search(stripped):
                scores[lang] += weight
                methods_hit[lang].add("Syntax Analysis")

    # Small bonus if valid Python AST and at least one Python pattern matched
    if py_syntax_valid and scores["Python"] >= 14:
        # Don't let pure JS `let x = 1` or plain assignments fool AST unless Python cues dominate
        if not re.search(r"\b(const|let|var|function|public|private|System\.out|printf|fmt\.|println!|SELECT\b)\b", stripped):
            scores["Python"] += 28
            methods_hit["Python"].add("Parser Check")
    # Also guard against `print("...")` falsely triggering Ruby/PHP/C/Java
    if re.search(r"(?m)^\s*print\s*\(", stripped) and not re.search(r"\b(System\.out|printf|fmt\.Print|println!|echo\b|console\.log|Write-Host|local\s+|my\s+\$)\b", stripped):
        scores["Python"] = max(scores["Python"], 44)
        methods_hit["Python"].add("Syntax Analysis")
    # SCSS overrides CSS when SCSS features exist
    if scores.get("SCSS", 0) >= 34:
        scores["SCSS"] = max(scores["SCSS"], scores.get("CSS", 0) + 20)
    # Angular TypeScript overrides plain TypeScript
    if scores.get("Angular TypeScript", 0) >= 50:
        scores["Angular TypeScript"] = max(scores["Angular TypeScript"], scores.get("TypeScript", 0) + 25)
    # PowerShell vs PHP on `$var =`
    if scores.get("PowerShell", 0) >= 38 and "<?php" not in stripped.lower():
        scores["PHP"] *= 0.2
    # Scala vs Kotlin
    if scores.get("Scala", 0) >= 40:
        scores["Kotlin"] *= 0.4
    # Lua vs Ruby on `end`
    if scores.get("Lua", 0) >= 35:
        scores["Ruby"] *= 0.3
    # Python vs Bash on `#!/bin/bash`
    if scores.get("Bash", 0) >= 65:
        scores["Shell"] *= 0.5

    # Disambiguate closely related language families cleanly
    # C++ vs C
    if scores["C++"] >= 28 and scores["C"] > 0:
        scores["C++"] += 15
    # TypeScript vs JavaScript
    if scores["TypeScript"] >= 24 and scores["JavaScript"] > 0:
        scores["TypeScript"] += scores["JavaScript"] * 0.5
        methods_hit["TypeScript"].update(methods_hit["JavaScript"])
    # TSX / JSX vs TS / JS
    has_jsx_syntax = scores["JSX"] >= 24
    if has_jsx_syntax:
        if scores["TypeScript"] >= 24 or scores["TSX"] >= 28:
            scores["TSX"] += max(scores["JSX"], scores["TypeScript"]) * 0.65
            methods_hit["TSX"].add("Syntax Analysis")
        else:
            scores["JSX"] += scores["JavaScript"] * 0.45
            methods_hit["JSX"].add("Syntax Analysis")
    # Vue SFC over raw HTML
    if re.search(r"<template[\s>]", stripped, re.IGNORECASE) and re.search(r"<script[\s>]", stripped, re.IGNORECASE):
        scores["Vue"] += 40
    # PHP mixed with HTML should be PHP
    if re.search(r"<\?php\b", stripped, re.IGNORECASE):
        scores["PHP"] = max(scores["PHP"], scores["HTML"] + 45)
        methods_hit["PHP"].add("Syntax Analysis")
    # HTML with full document should outrank bare XML
    if re.search(r"<!DOCTYPE\s+html>|<html[\s>]", stripped, re.IGNORECASE):
        scores["HTML"] += 40
        scores["XML"] *= 0.2
    # Java vs C#
    if scores["Java"] >= 25 and re.search(r"\b(System\.out|import\s+java\.)", stripped):
        scores["C#"] *= 0.3
    # JavaScript `var` / `console.log` vs C#
    if re.search(r"\bconsole\.(log|error|warn)\b", stripped):
        scores["C#"] *= 0.2
    # Python vs Ruby (`def` without `end` favors Python; `end` favors Ruby)
    if re.search(r"(?m)^\s*def\s+\w+.*:", stripped):
        scores["Ruby"] *= 0.25
    elif re.search(r"(?m)^\s*end\s*$", stripped) and re.search(r"(?m)^\s*def\s+\w+", stripped):
        scores["Ruby"] += 24
    # Rust vs Go (`fn ` vs `func `)
    if re.search(r"\bfunc\s+", stripped):
        scores["Rust"] *= 0.3
    # Shell vs YAML (`#!/bin/` or `echo `)
    if shebang_lang == "Shell" or scores["Shell"] >= 35:
        scores["YAML"] *= 0.2
    # Avoid classifying CSS blocks as JSON
    if scores["CSS"] >= 35:
        scores["JSON"] *= 0.2
        scores["YAML"] *= 0.2
    # Avoid classifying SQL keywords inside prose if JSON/code dominates
    if scores["Python"] >= 45 or scores["JavaScript"] >= 45 or scores["Java"] >= 45:
        # Only boost SQL if statement starts with SQL or has no host language structure
        if not re.match(r"(?is)^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|WITH)\b", stripped):
            scores["SQL"] *= 0.45

    # Detect frameworks
    frameworks = [name for name, pat in FRAMEWORK_PATTERNS if pat.search(stripped)]

    # Rank syntax-based candidates
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_lang, top_score = ranked[0]
    candidates = [
        {"language": lang, "score": round(min(99.0, sc), 1)}
        for lang, sc in ranked[:4]
        if sc >= 10
    ]

    # Extension vs syntax conflict detection
    extension_conflict = False
    conflict_message: Optional[str] = None
    final_lang = top_lang
    final_confidence = 0
    method = "Syntax Analysis"
    reason = ""

    if ext_lang:
        ext_score = scores.get(ext_lang, 0.0)
        # Allow compatible family extensions (.js containing JSX, .ts containing TSX, .h with C++)
        compatible = (
            (ext_lang == "JavaScript" and top_lang == "JSX")
            or (ext_lang == "TypeScript" and top_lang == "TSX")
            or (ext_lang == "C" and top_lang == "C++")
            or (ext_lang == "XML" and top_lang == "HTML")
        )
        if compatible and top_score >= 30:
            final_lang = top_lang
            final_confidence = int(min(98, max(78, top_score)))
            method = "File Extension + Syntax Analysis"
            reason = f"Extension '{ext}' is compatible with detected {top_lang} syntax."
        elif top_score >= 42 and top_lang != ext_lang and top_score >= ext_score + 26:
            # Clear conflict between file extension and actual code syntax!
            extension_conflict = True
            final_lang = top_lang
            final_confidence = int(min(96, max(62, top_score)))
            method = "Syntax Analysis (Extension Conflict)"
            conflict_message = (
                f"File extension '{ext}' suggests {ext_lang}, but the source code strongly matches {top_lang}. "
                f"Analyzing as {top_lang}."
            )
            reason = conflict_message
        elif ext_score >= 12:
            final_lang = ext_lang
            final_confidence = int(min(99, max(82, 65 + ext_score * 0.4)))
            used = sorted(methods_hit.get(ext_lang, set()))
            method = "File Extension + " + " + ".join(used) if used else "File Extension"
            reason = f"Detected {ext_lang} from file extension '{ext}' corroborated by source syntax."
        elif top_score < 25:
            final_lang = ext_lang
            final_confidence = 70
            method = "File Extension"
            reason = f"Detected {ext_lang} primarily from file extension '{ext}'; limited syntax cues present."
        else:
            final_lang = top_lang
            final_confidence = int(min(95, max(58, top_score)))
            method = "Syntax Analysis"
            reason = f"Detected {top_lang} from syntax patterns."
    else:
        # Pure paste (no filename extension)
        if _looks_like_plain_prose(stripped) and top_score < 35:
            return DetectionResult(
                language="Unknown",
                display_name="Language Not Recognized",
                recognized=False,
                confidence=int(max(0, min(25, top_score))),
                detection_method="Syntax Analysis",
                is_valid_source_code=False,
                reason=(
                    "The input appears to be plain text rather than recognizable source code. "
                    "Provide more code or upload a file with a recognized extension."
                ),
                candidates=candidates,
            )

        if top_score < 20:
            return DetectionResult(
                language="Unknown",
                display_name="Language Not Recognized",
                recognized=False,
                confidence=int(max(0, min(30, top_score))),
                detection_method="Syntax Analysis",
                is_valid_source_code=False,
                reason=(
                    "Insufficient syntax indicators to reliably identify the programming language. "
                    "Upload a file with an extension or paste a larger code snippet."
                ),
                candidates=candidates,
            )

        final_lang = top_lang
        # Map raw score smoothly to 40..99 confidence range
        final_confidence = int(min(99, max(40, 32 + top_score * 0.72)))
        hit_list = sorted(methods_hit.get(final_lang, {"Syntax Analysis"}))
        method = " + ".join(hit_list)
        reason = f"Identified as {final_lang} via {method.lower()}."

    mixed = _detect_mixed_languages(stripped, final_lang)

    return DetectionResult(
        language=final_lang,
        display_name=final_lang,
        recognized=True,
        confidence=final_confidence,
        detection_method=method,
        file_extension=ext,
        monaco_language=LANGUAGE_TO_MONACO.get(final_lang, "plaintext"),
        frameworks=frameworks,
        mixed_languages=mixed,
        is_valid_source_code=True,
        extension_conflict=extension_conflict,
        conflict_message=conflict_message,
        reason=reason,
        candidates=candidates,
    )
