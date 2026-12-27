import re
from typing import Tuple
from urllib.parse import urlparse

GITHUB_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9])?$")


class InvalidGitHubURLError(ValueError):
    """Raised when a URL is not a valid public GitHub repository URL."""


def parse_github_repo_url(raw_url: str) -> Tuple[str, str]:
    """Strictly validate and parse a GitHub repository URL into (owner, repo).

    Only accepts https://github.com/<owner>/<repo> (optional trailing slash or .git).
    Rejects arbitrary hosts, embedded credentials, IP addresses, or subpaths beyond repo.
    """
    if not raw_url or not isinstance(raw_url, str):
        raise InvalidGitHubURLError("Please provide a GitHub repository URL.")

    url = raw_url.strip()
    if len(url) > 500:
        raise InvalidGitHubURLError("GitHub URL is too long.")

    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise InvalidGitHubURLError("Only HTTPS GitHub URLs (https://github.com/owner/repo) are allowed.")
    if parsed.netloc.lower() != "github.com":
        raise InvalidGitHubURLError("Only github.com repository URLs are permitted.")
    if parsed.username or parsed.password:
        raise InvalidGitHubURLError("URLs containing credentials are not permitted.")
    if parsed.port is not None:
        raise InvalidGitHubURLError("Custom ports are not permitted in GitHub URLs.")

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) != 2:
        raise InvalidGitHubURLError(
            "URL must point to a repository root, e.g. https://github.com/owner/repository."
        )

    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]

    if not GITHUB_NAME_RE.match(owner) or not GITHUB_NAME_RE.match(repo):
        raise InvalidGitHubURLError("Invalid GitHub owner or repository name format.")
    if owner in {".", ".."} or repo in {".", ".."}:
        raise InvalidGitHubURLError("Invalid repository path segments.")

    return owner, repo
