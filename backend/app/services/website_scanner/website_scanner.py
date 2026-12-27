import json
import logging
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
from app.core.database import SessionLocal
from app.models.website_scan import WebsiteScan
from app.security.url_validator import UnsafeURLError, resolve_and_validate_url
from app.services.website_scanner.accessibility_analyzer import analyze_accessibility
from app.services.website_scanner.performance_analyzer import analyze_performance
from app.services.website_scanner.security_analyzer import analyze_security, check_tls_certificate
from app.services.website_scanner.seo_analyzer import analyze_seo
from app.services.website_scanner.website_crawler import is_same_origin, parse_page_html

logger = logging.getLogger(__name__)

MAX_PAGES = 10
MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB HTML cap
MAX_REDIRECTS = 5
MAX_ASSET_CHECKS = 15
REQUEST_TIMEOUT = 12.0


def _update_scan(scan_id: str, **fields) -> None:
    db = SessionLocal()
    try:
        db.query(WebsiteScan).filter(WebsiteScan.id == scan_id).update(fields)
        db.commit()
    finally:
        db.close()


def _safe_fetch(client: httpx.Client, url: str, method: str = "GET") -> Tuple[Optional[httpx.Response], str, int, List[str]]:
    """Fetch a public URL with manual SSRF-checked redirect following."""
    current = url
    redirects: List[str] = []
    started = time.monotonic()

    for _ in range(MAX_REDIRECTS + 1):
        safe_url, _ = resolve_and_validate_url(current)
        with client.stream(method, safe_url, follow_redirects=False) as resp:
            if resp.status_code in {301, 302, 303, 307, 308}:
                loc = resp.headers.get("location")
                if not loc:
                    break
                next_url = str(resp.url.join(loc))
                redirects.append(f"{resp.status_code} → {next_url}")
                current = next_url
                continue

            if method == "GET":
                chunks: List[bytes] = []
                total = 0
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        break
                    chunks.append(chunk)
                resp._content = b"".join(chunks)
            elapsed_ms = int((time.monotonic() - started) * 1000)
            return resp, str(resp.url), elapsed_ms, redirects

    raise UnsafeURLError("Too many redirects detected (exceeded limit of 5 hops).")


def _dedupe_findings(findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    out = []
    for f in findings:
        key = (f.get("category"), f.get("title"), f.get("affected_url"))
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def run_website_scan_job(scan_id: str, target_url: str) -> None:
    """Background task executing passive, SSRF-safe crawling & technical analysis."""
    headers_cfg = {
        "User-Agent": "CodeGuardian-AI-WebsiteScanner/1.0 (+passive-security-audit)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    all_findings: List[Dict[str, Any]] = []
    pages_summary: List[Dict[str, Any]] = []
    visited: set[str] = set()
    queue: deque[str] = deque()
    checked_assets: set[str] = set()
    oversized_images: List[Dict[str, object]] = []
    tls_info: Optional[Dict[str, object]] = None
    root_response_ms = 0

    try:
        _update_scan(scan_id, status="running", progress=10, current_step="Validating URL and DNS...")
        normalized_root, _ = resolve_and_validate_url(target_url)
        queue.append(normalized_root)

        with httpx.Client(timeout=REQUEST_TIMEOUT, headers=headers_cfg) as client:
            # Passive TLS inspection on root URL
            cert_finding, tls_info = check_tls_certificate(normalized_root)
            if cert_finding:
                all_findings.append(cert_finding)

            # Check robots.txt and sitemap.xml
            parsed_root = urlparse(normalized_root)
            site_origin = f"{parsed_root.scheme}://{parsed_root.hostname}"
            has_robots: Optional[bool] = None
            has_sitemap: Optional[bool] = None
            try:
                r_rob, _, _, _ = _safe_fetch(client, f"{site_origin}/robots.txt", method="GET")
                has_robots = bool(r_rob and r_rob.status_code == 200)
            except Exception:
                has_robots = False
            try:
                r_map, _, _, _ = _safe_fetch(client, f"{site_origin}/sitemap.xml", method="GET")
                has_sitemap = bool(r_map and r_map.status_code == 200)
            except Exception:
                has_sitemap = False

            while queue and len(visited) < MAX_PAGES:
                url = queue.popleft()
                if url in visited:
                    continue
                visited.add(url)
                is_root = len(visited) == 1

                prog = min(85, 15 + int((len(visited) / MAX_PAGES) * 65))
                _update_scan(
                    scan_id,
                    progress=prog,
                    pages_scanned=len(visited),
                    current_step=f"Scanning page {len(visited)}: {url[:80]}",
                )

                try:
                    resp, final_url, elapsed_ms, redirects = _safe_fetch(client, url, method="GET")
                except UnsafeURLError as exc:
                    all_findings.append(
                        {
                            "id": f"ERR-URL-{len(visited)}",
                            "title": "Blocked or unsafe redirect/URL",
                            "category": "Errors",
                            "severity": "High",
                            "affected_url": url,
                            "description": str(exc),
                            "evidence": url,
                            "recommendation": "Ensure all redirects point to valid public HTTP/HTTPS hosts.",
                        }
                    )
                    continue
                except httpx.TimeoutException:
                    all_findings.append(
                        {
                            "id": f"ERR-TO-{len(visited)}",
                            "title": "Page request timed out",
                            "category": "Errors",
                            "severity": "High",
                            "affected_url": url,
                            "description": f"The server did not respond within {int(REQUEST_TIMEOUT)} seconds.",
                            "evidence": f"Timeout after {int(REQUEST_TIMEOUT)}s",
                            "recommendation": "Investigate server latency, cold starts, or network reachability.",
                        }
                    )
                    continue
                except Exception as exc:
                    all_findings.append(
                        {
                            "id": f"ERR-NET-{len(visited)}",
                            "title": "Failed to load page",
                            "category": "Errors",
                            "severity": "Critical" if is_root else "High",
                            "affected_url": url,
                            "description": f"Connection failed while requesting {url}.",
                            "evidence": type(exc).__name__,
                            "recommendation": "Verify the server is online, reachable, and serving valid HTTP responses.",
                        }
                    )
                    continue

                if resp is None:
                    continue
                if is_root:
                    root_response_ms = elapsed_ms

                status_code = resp.status_code
                content_type = (resp.headers.get("content-type") or "").lower()
                html_text = resp.text if "html" in content_type else ""
                html_bytes = len(resp.content or b"")

                pages_summary.append(
                    {
                        "url": final_url,
                        "status_code": status_code,
                        "response_time_ms": elapsed_ms,
                        "size_bytes": html_bytes,
                        "redirects": len(redirects),
                    }
                )

                if status_code >= 500:
                    all_findings.append(
                        {
                            "id": f"ERR-5XX-{len(visited)}",
                            "title": f"Server error (HTTP {status_code})",
                            "category": "Errors",
                            "severity": "Critical",
                            "affected_url": final_url,
                            "description": f"Page returned server error status {status_code}.",
                            "evidence": f"HTTP {status_code}",
                            "recommendation": "Inspect server logs and fix the unhandled backend exception or misconfiguration.",
                        }
                    )
                    continue
                if status_code >= 400:
                    all_findings.append(
                        {
                            "id": f"ERR-4XX-{len(visited)}",
                            "title": f"Broken page or client error (HTTP {status_code})",
                            "category": "Errors",
                            "severity": "High",
                            "affected_url": final_url,
                            "description": f"Accessible link returned HTTP {status_code}.",
                            "evidence": f"HTTP {status_code}",
                            "recommendation": "Fix the broken route, add a redirect, or remove dead links.",
                        }
                    )
                    continue

                if len(redirects) >= 3:
                    all_findings.append(
                        {
                            "id": f"ERR-REDIR-{len(visited)}",
                            "title": "Long redirect chain detected",
                            "category": "Errors",
                            "severity": "Medium",
                            "affected_url": url,
                            "description": f"URL went through {len(redirects)} redirects before reaching the destination.",
                            "evidence": " | ".join(redirects[:4]),
                            "recommendation": "Update links to point directly to the final destination URL.",
                        }
                    )

                if not html_text:
                    continue

                parsed = parse_page_html(html_text, final_url)

                # Enqueue same-origin internal HTML links
                for link in parsed.links:
                    href = link.get("href") or ""
                    if href and is_same_origin(normalized_root, href):
                        clean_href = href.split("#", 1)[0]
                        if clean_href not in visited and clean_href not in queue and len(visited) + len(queue) < MAX_PAGES * 2:
                            if not clean_href.lower().endswith((".pdf", ".zip", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")):
                                queue.append(clean_href)

                # Sample asset reachability & image sizes (bounded to keep scans fast and polite)
                if is_root:
                    _update_scan(scan_id, progress=88, current_step="Checking images and static assets...")
                    asset_candidates = [img["src"] for img in parsed.images if img.get("src")]
                    asset_candidates += [str(s["src"]) for s in parsed.scripts if s.get("src")]
                    asset_candidates += parsed.stylesheets
                    for asset_url in asset_candidates:
                        if len(checked_assets) >= MAX_ASSET_CHECKS or asset_url in checked_assets:
                            continue
                        checked_assets.add(asset_url)
                        try:
                            ar, _, _, _ = _safe_fetch(client, asset_url, method="HEAD")
                            if ar and ar.status_code >= 400:
                                # Retry once with GET in case HEAD is unsupported (405)
                                if ar.status_code == 405:
                                    ar, _, _, _ = _safe_fetch(client, asset_url, method="GET")
                            if ar and ar.status_code >= 400:
                                all_findings.append(
                                    {
                                        "id": f"ERR-ASSET-{len(checked_assets)}",
                                        "title": f"Missing or broken resource (HTTP {ar.status_code})",
                                        "category": "Errors",
                                        "severity": "High",
                                        "affected_url": asset_url,
                                        "description": "A referenced image, script, or stylesheet returned an error status.",
                                        "evidence": f"HTTP {ar.status_code}",
                                        "recommendation": "Verify the asset path and ensure the file is deployed cleanly.",
                                    }
                                )
                            elif ar:
                                cl = ar.headers.get("content-length")
                                ct = (ar.headers.get("content-type") or "").lower()
                                if cl and cl.isdigit() and "image/" in ct and int(cl) > 350_000:
                                    oversized_images.append({"url": asset_url, "bytes": int(cl)})
                        except Exception:
                            continue

                headers_dict = dict(resp.headers)
                set_cookies = resp.headers.get_list("set-cookie")

                all_findings.extend(
                    analyze_performance(final_url, elapsed_ms, html_bytes, headers_dict, parsed, oversized_images if is_root else [])
                )
                all_findings.extend(
                    analyze_seo(final_url, parsed, has_robots=has_robots, has_sitemap=has_sitemap, is_root=is_root)
                )
                all_findings.extend(analyze_accessibility(final_url, parsed))
                all_findings.extend(analyze_security(final_url, headers_dict, set_cookies, parsed, is_root=is_root))

        deduped = _dedupe_findings(all_findings)
        sev_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Informational": 0}
        for f in deduped:
            sev = f.get("severity", "Low")
            sev_counts[sev] = sev_counts.get(sev, 0) + 1

        results_payload = {
            "url": normalized_root,
            "pages": pages_summary,
            "tls": tls_info,
            "robots_txt": has_robots,
            "sitemap_xml": has_sitemap,
            "assets_checked": len(checked_assets),
            "findings": deduped,
            "checks_performed": [
                "Availability, HTTP status codes & redirect chains (passive, up to 10 internal pages)",
                "TLS/SSL certificate validity & expiration inspection",
                "OWASP passive security HTTP headers, mixed content & cookie flags",
                "HTML SEO checks (title, meta description, canonical, viewport, H1, robots.txt, sitemap.xml)",
                "Static HTML accessibility checks (lang, alt, form labels, buttons, heading order, duplicate IDs)",
                "Performance metrics (TTFB, HTML size, compression, caching, render-blocking scripts, sampled image sizes)",
            ],
            "checks_not_performed": [
                "Core Web Vitals (LCP, INP, CLS) — require real browser rendering",
                "Runtime JavaScript console errors & dynamic SPA routes — require headless Chromium",
                "Color contrast ratios & keyboard focus navigation — require rendered CSS evaluation",
                "Authenticated pages, active vulnerability exploitation & remote server source-code inspection",
            ],
            "disclaimer": (
                "Automated passive scanning cannot guarantee a website is completely secure or bug-free. "
                "Only public responses were inspected."
            ),
        }

        _update_scan(
            scan_id,
            status="completed",
            progress=100,
            current_step="Scan completed.",
            pages_scanned=len(visited),
            response_time_ms=root_response_ms,
            critical_count=sev_counts["Critical"],
            high_count=sev_counts["High"],
            medium_count=sev_counts["Medium"],
            low_count=sev_counts["Low"],
            info_count=sev_counts["Informational"],
            results_json=json.dumps(results_payload),
            completed_at=datetime.now(timezone.utc),
        )
    except UnsafeURLError as exc:
        _update_scan(
            scan_id,
            status="failed",
            progress=100,
            current_step="Blocked by URL safety policy.",
            error_message=str(exc),
            completed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        logger.exception("Website scan %s failed: %s", scan_id, type(exc).__name__)
        _update_scan(
            scan_id,
            status="failed",
            progress=100,
            current_step="Scan failed.",
            error_message="Scan could not be completed due to an unexpected network or parsing error.",
            completed_at=datetime.now(timezone.utc),
        )
