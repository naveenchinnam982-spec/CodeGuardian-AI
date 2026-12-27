import ipaddress
import socket
from typing import Tuple
from urllib.parse import urlparse, urlunparse

ALLOWED_SCHEMES = {"http", "https"}
ALLOWED_PORTS = {None, 80, 443}
BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata.goog",
    "169.254.169.254",
    "100.100.100.200",
}


class UnsafeURLError(ValueError):
    """Raised when a target URL fails validation or SSRF safety checks."""


def _is_ip_public(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return False
    # Explicitly block carrier-grade NAT (RFC 6598: 100.64.0.0/10)
    if isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"):
        return False
    return True


def normalize_public_url(raw_url: str) -> str:
    """Validate syntax and normalize a public HTTP/HTTPS URL (without network DNS check)."""
    if not raw_url or not isinstance(raw_url, str):
        raise UnsafeURLError("Please enter a website URL.")

    url = raw_url.strip()
    if len(url) > 2048:
        raise UnsafeURLError("URL is too long (maximum 2048 characters).")

    if "://" in url:
        scheme_prefix = url.split("://", 1)[0].lower()
        if scheme_prefix not in ALLOWED_SCHEMES:
            raise UnsafeURLError("Only http:// and https:// URLs are allowed.")
    else:
        url = "https://" + url

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeURLError("Only http:// and https:// URLs are allowed.")
    if parsed.username or parsed.password:
        raise UnsafeURLError("URLs containing embedded credentials are not permitted.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise UnsafeURLError("URL must include a valid domain name.")
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith((".local", ".internal", ".localhost")):
        raise UnsafeURLError("Scanning internal, localhost, or cloud metadata hosts is prohibited.")

    # Reject direct IP literals that are non-public (do NOT swallow UnsafeURLError!)
    ip_obj = None
    try:
        ip_obj = ipaddress.ip_address(hostname)
    except ValueError:
        ip_obj = None
    if ip_obj is not None and not _is_ip_public(hostname):
        raise UnsafeURLError("Scanning private, loopback, or reserved IP addresses is prohibited.")

    if parsed.port not in ALLOWED_PORTS:
        raise UnsafeURLError("Only standard HTTP/HTTPS ports (80, 443) are allowed.")

    clean_path = parsed.path or "/"
    return urlunparse((parsed.scheme.lower(), hostname, clean_path, "", parsed.query, ""))


def resolve_and_validate_url(raw_url: str) -> Tuple[str, str]:
    """Validate URL syntax AND resolve DNS to ensure every target IP is public (SSRF / DNS rebinding defense)."""
    normalized = normalize_public_url(raw_url)
    parsed = urlparse(normalized)
    hostname = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeURLError(f"Could not resolve hostname '{hostname}'. Verify the domain exists.") from exc

    if not infos:
        raise UnsafeURLError(f"No IP addresses resolved for '{hostname}'.")

    first_public_ip = ""
    for info in infos:
        ip_str = info[4][0]
        if not _is_ip_public(ip_str):
            raise UnsafeURLError(
                f"Blocked target '{hostname}': resolved to non-public address ({ip_str})."
            )
        if not first_public_ip:
            first_public_ip = ip_str

    return normalized, first_public_ip
