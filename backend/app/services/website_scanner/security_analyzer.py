import socket
import ssl
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

from app.services.website_scanner.website_crawler import PageExtractor

Tuple_CertResult = Tuple[Optional[Dict[str, str]], Optional[Dict[str, object]]]


def _finding(fid: str, title: str, severity: str, url: str, description: str, evidence: str, recommendation: str) -> Dict[str, str]:
    return {
        "id": fid,
        "title": title,
        "category": "Security",
        "severity": severity,
        "affected_url": url,
        "description": description,
        "evidence": evidence,
        "recommendation": recommendation,
    }


def check_tls_certificate(url: str, timeout: int = 8) -> Tuple_CertResult:
    """Passively inspect TLS certificate validity and expiration date."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return None, None
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((parsed.hostname, 443), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=parsed.hostname) as ssock:
                cert = ssock.getpeercert()
                not_after = cert.get("notAfter") if cert else None
                if not_after:
                    expires = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                    days_left = (expires - datetime.now(timezone.utc)).days
                    if days_left < 14:
                        return (
                            _finding(
                                "SEC-TLS-EXP",
                                "TLS/SSL certificate expiring soon",
                                "High",
                                url,
                                f"Certificate expires in {days_left} day(s).",
                                f"notAfter: {not_after}",
                                "Renew your TLS certificate promptly and verify automatic renewal.",
                            ),
                            {"valid": True, "expires_at": expires.isoformat(), "days_remaining": days_left},
                        )
                    return None, {"valid": True, "expires_at": expires.isoformat(), "days_remaining": days_left}
                return None, {"valid": True}
    except ssl.SSLError as exc:
        return (
            _finding(
                "SEC-TLS-ERR",
                "TLS/SSL certificate verification failed",
                "Critical",
                url,
                "The server's TLS certificate could not be validated by the default trust store.",
                str(exc)[:220],
                "Install a valid CA-signed certificate (e.g., Let's Encrypt) with the complete certificate chain.",
            ),
            {"valid": False, "error": str(exc)[:180]},
        )
    except Exception:
        return None, None


def analyze_security(
    url: str,
    headers: Dict[str, str],
    set_cookie_headers: List[str],
    parsed: PageExtractor,
    is_root: bool = False,
) -> List[Dict[str, str]]:
    """Passive OWASP-aligned security header and configuration checks."""
    findings: List[Dict[str, str]] = []
    lower_headers = {k.lower(): v for k, v in headers.items()}
    is_https = urlparse(url).scheme == "https"

    if not is_https:
        findings.append(
            _finding(
                "SEC-001",
                "Website served over unencrypted HTTP",
                "Critical",
                url,
                "Data transmitted over plain HTTP can be intercepted or modified in transit.",
                "Scheme: http://",
                "Enable HTTPS with a valid TLS certificate and redirect all HTTP traffic to HTTPS.",
            )
        )

    if is_root:
        recommended_headers = [
            (
                "strict-transport-security",
                "SEC-H-HSTS",
                "Missing Strict-Transport-Security (HSTS) header",
                "Medium",
                "HSTS instructs browsers to enforce HTTPS on future visits.",
                "Add header: Strict-Transport-Security: max-age=31536000; includeSubDomains",
            ),
            (
                "content-security-policy",
                "SEC-H-CSP",
                "Missing Content-Security-Policy (CSP) header",
                "Medium",
                "CSP helps mitigate Cross-Site Scripting (XSS) and unauthorized resource loading.",
                "Define a restrictive Content-Security-Policy tailored to your trusted origins.",
            ),
            (
                "x-content-type-options",
                "SEC-H-XCTO",
                "Missing X-Content-Type-Options header",
                "Low",
                "Without nosniff, browsers may MIME-sniff responses into executable formats.",
                "Add header: X-Content-Type-Options: nosniff",
            ),
            (
                "x-frame-options",
                "SEC-H-XFO",
                "Missing X-Frame-Options header",
                "Low",
                "Helps protect against clickjacking attacks (unless CSP frame-ancestors is set).",
                "Add header: X-Frame-Options: DENY (or SAMEORIGIN), or CSP frame-ancestors.",
            ),
            (
                "referrer-policy",
                "SEC-H-REF",
                "Missing Referrer-Policy header",
                "Low",
                "Controls how much URL information is leaked to external origins on navigation.",
                "Add header: Referrer-Policy: strict-origin-when-cross-origin",
            ),
        ]
        for hdr, fid, title, sev, desc, rec in recommended_headers:
            if hdr not in lower_headers:
                # Don't duplicate X-Frame-Options if CSP already sets frame-ancestors
                if hdr == "x-frame-options" and "frame-ancestors" in lower_headers.get("content-security-policy", ""):
                    continue
                if hdr == "strict-transport-security" and not is_https:
                    continue
                findings.append(_finding(fid, title, sev, url, desc, f"Header '{hdr}' absent", rec))

        # Server / framework version exposure
        for leak_hdr in ("x-powered-by", "server"):
            val = lower_headers.get(leak_hdr, "")
            if val and any(ch.isdigit() for ch in val):
                findings.append(
                    _finding(
                        f"SEC-LEAK-{leak_hdr.upper()}",
                        f"Server technology version disclosed in '{leak_hdr}' header",
                        "Low",
                        url,
                        f"Public response header exposes '{leak_hdr}: {val}'.",
                        f"{leak_hdr}: {val}",
                        f"Suppress or strip version strings from the '{leak_hdr}' response header.",
                    )
                )

    if parsed.mixed_content_urls:
        findings.append(
            _finding(
                "SEC-MIXED",
                "Mixed content (HTTP resources on HTTPS page)",
                "High",
                url,
                f"Detected {len(parsed.mixed_content_urls)} insecure http:// subresource reference(s) on an HTTPS page.",
                ", ".join(parsed.mixed_content_urls[:4]),
                "Update all script, stylesheet, image, and link URLs to https://.",
            )
        )

    for cookie in set_cookie_headers[:5]:
        low = cookie.lower()
        name = cookie.split("=", 1)[0].strip()
        missing_flags = []
        if is_https and "secure" not in low:
            missing_flags.append("Secure")
        if "httponly" not in low and any(k in name.lower() for k in ("sess", "token", "auth", "jwt")):
            missing_flags.append("HttpOnly")
        if "samesite" not in low:
            missing_flags.append("SameSite")
        if missing_flags:
            findings.append(
                _finding(
                    f"SEC-COOKIE-{name[:16]}",
                    f"Cookie '{name}' missing security attribute(s)",
                    "Medium",
                    url,
                    f"Set-Cookie for '{name}' is missing: {', '.join(missing_flags)}.",
                    cookie.split(";")[0][:80],
                    f"Add {', '.join(missing_flags)} flag(s) to sensitive cookies.",
                )
            )

    if parsed.inline_event_handlers > 0:
        findings.append(
            _finding(
                "SEC-INLINE-EVT",
                "Inline HTML event handler attributes detected",
                "Low",
                url,
                f"Found {parsed.inline_event_handlers} inline event handler attribute(s) (e.g., onclick=...).",
                f"Count: {parsed.inline_event_handlers}",
                "Prefer addEventListener() in external scripts to support strict Content-Security-Policy.",
            )
        )

    return findings
