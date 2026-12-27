from typing import Dict, List

from app.services.website_scanner.website_crawler import PageExtractor


def _finding(fid: str, title: str, severity: str, url: str, description: str, evidence: str, recommendation: str) -> Dict[str, str]:
    return {
        "id": fid,
        "title": title,
        "category": "SEO",
        "severity": severity,
        "affected_url": url,
        "description": description,
        "evidence": evidence,
        "recommendation": recommendation,
    }


def analyze_seo(
    url: str,
    parsed: PageExtractor,
    has_robots: bool | None = None,
    has_sitemap: bool | None = None,
    is_root: bool = False,
) -> List[Dict[str, str]]:
    findings: List[Dict[str, str]] = []

    if not parsed.title:
        findings.append(
            _finding(
                "SEO-001",
                "Missing page <title> tag",
                "High",
                url,
                "Search engines and browser tabs rely on <title> to identify the page.",
                "No <title> text found",
                "Add a unique, descriptive <title> (roughly 30–60 characters) inside <head>.",
            )
        )
    elif len(parsed.title) < 15 or len(parsed.title) > 70:
        findings.append(
            _finding(
                "SEO-002",
                "Suboptimal <title> length",
                "Low",
                url,
                f"Page title length is {len(parsed.title)} characters (ideal range is roughly 30–60).",
                f"Title: \"{parsed.title[:90]}\"",
                "Refine the <title> text so it summarizes the page concisely without truncation.",
            )
        )

    if not parsed.meta_description:
        findings.append(
            _finding(
                "SEO-003",
                "Missing meta description",
                "Medium",
                url,
                "No <meta name=\"description\"> tag was found on this page.",
                "Missing meta description",
                "Add a concise <meta name=\"description\" content=\"...\"> (120–160 characters).",
            )
        )

    if not parsed.viewport:
        findings.append(
            _finding(
                "SEO-004",
                "Missing mobile viewport meta tag",
                "High",
                url,
                "Pages without a viewport meta tag scale poorly on mobile devices.",
                "Missing <meta name=\"viewport\">",
                "Add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\"> inside <head>.",
            )
        )

    h1_count = sum(1 for lvl, _ in parsed.headings if lvl == 1)
    if h1_count == 0:
        findings.append(
            _finding(
                "SEO-005",
                "Missing <h1> heading",
                "Medium",
                url,
                "No <h1> element was detected on the page (note: client-rendered SPAs may inject headings via JS).",
                "0 <h1> elements in initial HTML",
                "Include one clear <h1> heading describing the primary page topic.",
            )
        )
    elif h1_count > 1:
        findings.append(
            _finding(
                "SEO-006",
                "Multiple <h1> headings detected",
                "Low",
                url,
                f"Found {h1_count} <h1> elements on a single page.",
                f"<h1> count: {h1_count}",
                "Use a single primary <h1> and demote secondary section titles to <h2>/<h3>.",
            )
        )

    if not parsed.canonical:
        findings.append(
            _finding(
                "SEO-007",
                "Missing canonical URL tag",
                "Low",
                url,
                "No <link rel=\"canonical\"> tag was found to clarify the preferred URL.",
                "Missing canonical link",
                f"Add <link rel=\"canonical\" href=\"{url}\"> inside <head>.",
            )
        )

    if is_root:
        if has_robots is False:
            findings.append(
                _finding(
                    "SEO-008",
                    "robots.txt not found",
                    "Low",
                    url,
                    "No robots.txt file was reachable at the site root.",
                    "GET /robots.txt returned non-200",
                    "Publish a robots.txt file specifying crawl directives and sitemap location.",
                )
            )
        if has_sitemap is False:
            findings.append(
                _finding(
                    "SEO-009",
                    "sitemap.xml not found",
                    "Low",
                    url,
                    "No sitemap.xml file was reachable at the site root.",
                    "GET /sitemap.xml returned non-200",
                    "Generate and serve /sitemap.xml to help search engines discover all public pages.",
                )
            )

    return findings
