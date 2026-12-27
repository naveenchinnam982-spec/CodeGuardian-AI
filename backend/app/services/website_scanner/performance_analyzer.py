from typing import Dict, List

from app.services.website_scanner.website_crawler import PageExtractor


def _finding(
    fid: str,
    title: str,
    category: str,
    severity: str,
    url: str,
    description: str,
    evidence: str,
    recommendation: str,
) -> Dict[str, str]:
    return {
        "id": fid,
        "title": title,
        "category": category,
        "severity": severity,
        "affected_url": url,
        "description": description,
        "evidence": evidence,
        "recommendation": recommendation,
    }


def analyze_performance(
    url: str,
    response_time_ms: int,
    html_bytes: int,
    headers: Dict[str, str],
    parsed: PageExtractor,
    oversized_images: List[Dict[str, object]],
) -> List[Dict[str, str]]:
    findings: List[Dict[str, str]] = []
    lower_headers = {k.lower(): v for k, v in headers.items()}

    if response_time_ms > 3000:
        findings.append(
            _finding(
                "PERF-001",
                "Slow page response time",
                "Performance",
                "High",
                url,
                f"Initial HTML response took {response_time_ms} ms (above 3000 ms threshold).",
                f"TTFB / response time: {response_time_ms} ms",
                "Enable server-side caching, CDN edge delivery, or optimize database queries/cold starts.",
            )
        )
    elif response_time_ms > 1200:
        findings.append(
            _finding(
                "PERF-002",
                "Moderate page response latency",
                "Performance",
                "Medium",
                url,
                f"Initial HTML response took {response_time_ms} ms.",
                f"Response time: {response_time_ms} ms",
                "Consider CDN caching, HTTP keep-alive optimization, and reducing server processing time.",
            )
        )

    html_kb = round(html_bytes / 1024, 1)
    if html_bytes > 500_000:
        findings.append(
            _finding(
                "PERF-003",
                "Very large HTML document payload",
                "Performance",
                "High",
                url,
                f"The HTML document is {html_kb} KB before external assets.",
                f"HTML size: {html_kb} KB",
                "Paginate large content, remove unused inline data/scripts, and enable Brotli/Gzip compression.",
            )
        )
    elif html_bytes > 150_000:
        findings.append(
            _finding(
                "PERF-004",
                "Large HTML document size",
                "Performance",
                "Medium",
                url,
                f"HTML document payload is {html_kb} KB.",
                f"HTML size: {html_kb} KB",
                "Trim inline bloat and verify response compression is enabled.",
            )
        )

    if "content-encoding" not in lower_headers and html_bytes > 2048:
        findings.append(
            _finding(
                "PERF-005",
                "Response compression not detected",
                "Performance",
                "Low",
                url,
                "No Content-Encoding header (gzip/br) was returned on the HTML document.",
                "Missing Content-Encoding header",
                "Enable Brotli or Gzip compression on your CDN/web server.",
            )
        )

    if "cache-control" not in lower_headers:
        findings.append(
            _finding(
                "PERF-006",
                "Missing Cache-Control header",
                "Performance",
                "Low",
                url,
                "No Cache-Control directive was returned for this document.",
                "Missing Cache-Control header",
                "Set appropriate Cache-Control headers for static assets and HTML responses.",
            )
        )

    if parsed.head_blocking_scripts:
        findings.append(
            _finding(
                "PERF-007",
                "Render-blocking scripts detected in <head>",
                "Performance",
                "Medium",
                url,
                f"Found {len(parsed.head_blocking_scripts)} script(s) in <head> without defer, async, or type=\"module\".",
                ", ".join(parsed.head_blocking_scripts[:4]),
                "Add defer or async attributes, or move non-critical scripts to the end of <body>.",
            )
        )

    for idx, img in enumerate(oversized_images[:6], start=1):
        size_kb = round(int(img.get("bytes", 0)) / 1024, 1)
        findings.append(
            _finding(
                f"PERF-IMG-{idx}",
                "Oversized image resource",
                "Performance",
                "Medium",
                str(img.get("url") or url),
                f"Image download size is {size_kb} KB.",
                f"Content-Length: {size_kb} KB",
                "Compress and serve modern formats (WebP/AVIF) with responsive srcset dimensions.",
            )
        )

    return findings
