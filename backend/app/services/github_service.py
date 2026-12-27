import base64
from typing import Any, Dict, List
from urllib.parse import quote

import httpx
from app.core.config import get_settings
from app.core.constants import EXTENSION_TO_LANGUAGE
from app.security.github_validator import parse_github_repo_url

IGNORED_SEGMENTS = {
    "node_modules",
    ".git",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    "vendor",
    "coverage",
}


class GitHubAPIError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _headers() -> Dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "CodeGuardian-AI/1.0",
    }


def _detect_lang(path: str) -> str | None:
    dot_idx = path.rfind(".")
    if dot_idx == -1:
        return None
    return EXTENSION_TO_LANGUAGE.get(path[dot_idx:].lower())


def _handle_github_status(resp: httpx.Response, context: str) -> None:
    if resp.status_code == 200:
        return
    if resp.status_code == 404:
        raise GitHubAPIError(
            f"Repository or resource not found ({context}). Only public GitHub repositories are supported.",
            status_code=404,
        )
    if resp.status_code == 403:
        remaining = resp.headers.get("X-RateLimit-Remaining")
        if remaining == "0":
            raise GitHubAPIError(
                "GitHub API rate limit reached for unauthenticated requests. Please wait and retry later.",
                status_code=429,
            )
        raise GitHubAPIError("Access denied by GitHub API.", status_code=403)
    if resp.status_code == 429:
        raise GitHubAPIError("GitHub API rate limit exceeded. Please retry later.", status_code=429)
    raise GitHubAPIError(f"GitHub API error while fetching {context} (HTTP {resp.status_code}).", status_code=502)


async def inspect_repository(raw_url: str) -> Dict[str, Any]:
    """Fetch public repository metadata and list supported source files."""
    owner, repo = parse_github_repo_url(raw_url)
    settings = get_settings()
    base = settings.github_api_base.rstrip("/")

    async with httpx.AsyncClient(timeout=settings.github_timeout_seconds, headers=_headers()) as client:
        repo_resp = await client.get(f"{base}/repos/{owner}/{repo}")
        _handle_github_status(repo_resp, "repository metadata")
        meta = repo_resp.json()

        if meta.get("private"):
            raise GitHubAPIError("Private repositories are not supported without authorized integration.", status_code=403)

        default_branch = meta.get("default_branch") or "main"
        tree_resp = await client.get(
            f"{base}/repos/{owner}/{repo}/git/trees/{quote(default_branch, safe='')}?recursive=1"
        )
        _handle_github_status(tree_resp, "repository file tree")
        tree_data = tree_resp.json()

        files: List[Dict[str, Any]] = []
        for entry in tree_data.get("tree") or []:
            if entry.get("type") != "blob":
                continue
            path = entry.get("path") or ""
            size = int(entry.get("size") or 0)
            if not path or any(seg in IGNORED_SEGMENTS for seg in path.split("/")):
                continue
            if size <= 0 or size > settings.max_repo_file_bytes:
                continue
            lang = _detect_lang(path)
            if not lang:
                continue
            files.append(
                {
                    "path": path,
                    "size": size,
                    "language": lang,
                    "sha": entry.get("sha") or "",
                }
            )
            if len(files) >= settings.max_repo_files:
                break

        rate_rem = tree_resp.headers.get("X-RateLimit-Remaining")
        return {
            "owner": owner,
            "repo": repo,
            "full_name": meta.get("full_name") or f"{owner}/{repo}",
            "description": meta.get("description"),
            "default_branch": default_branch,
            "stars": int(meta.get("stargazers_count") or 0),
            "language": meta.get("language"),
            "html_url": meta.get("html_url") or f"https://github.com/{owner}/{repo}",
            "files": sorted(files, key=lambda x: x["path"]),
            "truncated": bool(tree_data.get("truncated")) or len(files) >= settings.max_repo_files,
            "rate_limit_remaining": int(rate_rem) if rate_rem and rate_rem.isdigit() else None,
        }


async def fetch_repository_file(owner: str, repo: str, file_path: str, ref: str) -> str:
    """Safely fetch the text content of a single file from a public GitHub repository."""
    if ".." in file_path.split("/") or file_path.startswith("/"):
        raise GitHubAPIError("Invalid file path requested.", status_code=400)

    settings = get_settings()
    base = settings.github_api_base.rstrip("/")
    encoded_path = quote(file_path, safe="/")

    async with httpx.AsyncClient(timeout=settings.github_timeout_seconds, headers=_headers()) as client:
        resp = await client.get(
            f"{base}/repos/{owner}/{repo}/contents/{encoded_path}",
            params={"ref": ref},
        )
        _handle_github_status(resp, f"file '{file_path}'")
        payload = resp.json()

        if isinstance(payload, list) or payload.get("type") != "file":
            raise GitHubAPIError(f"Path '{file_path}' is not a readable source file.", status_code=400)

        size = int(payload.get("size") or 0)
        if size > settings.max_repo_file_bytes:
            raise GitHubAPIError(
                f"File '{file_path}' exceeds maximum allowed size ({settings.max_repo_file_bytes} bytes).",
                status_code=400,
            )

        encoded_content = payload.get("content") or ""
        if payload.get("encoding") == "base64":
            return base64.b64decode(encoded_content).decode("utf-8", errors="replace")
        raise GitHubAPIError(f"Unsupported file encoding for '{file_path}'.", status_code=400)
