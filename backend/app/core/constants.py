import logging
import sys
from typing import Dict

from app.core.config import get_settings
from app.services.language_detector import ALL_DETECTABLE_LANGUAGES, EXTENSION_MAP

EXTENSION_TO_LANGUAGE: Dict[str, str] = EXTENSION_MAP

SUPPORTED_LANGUAGES = ALL_DETECTABLE_LANGUAGES

LANGUAGE_ALIASES: Dict[str, str] = {lang.lower(): lang for lang in SUPPORTED_LANGUAGES}
LANGUAGE_ALIASES.update(
    {
        "py": "Python",
        "python3": "Python",
        "js": "JavaScript",
        "node": "JavaScript",
        "ts": "TypeScript",
        "c++": "C++",
        "cpp": "C++",
        "cc": "C++",
        "cxx": "C++",
        "csharp": "C#",
        "cs": "C#",
        "golang": "Go",
        "htm": "HTML",
        "sh": "Shell",
        "shell script": "Shell",
        "bash": "Bash",
        "powershell": "PowerShell",
        "ps1": "PowerShell",
        "scss": "SCSS",
        "sass": "SCSS",
        "angular": "Angular TypeScript",
        "angular typescript": "Angular TypeScript",
        "react jsx": "JSX",
        "react tsx": "TSX",
        "r": "R",
        "scala": "Scala",
        "perl": "Perl",
        "lua": "Lua",
        "matlab": "MATLAB",
        "yml": "YAML",
        "reactjs": "React",
    }
)


def normalize_language(language: str | None, filename: str | None = None) -> str | None:
    """Resolve a language name from explicit selection or filename extension."""
    if language:
        key = language.strip().lower()
        if key in LANGUAGE_ALIASES:
            return LANGUAGE_ALIASES[key]
        if key in {"auto", "unknown", ""}:
            language = None
        else:
            return None
    if filename:
        dot_idx = filename.rfind(".")
        if dot_idx != -1:
            ext = filename[dot_idx:].lower()
            return EXTENSION_TO_LANGUAGE.get(ext)
    return None


def configure_logging() -> None:
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
