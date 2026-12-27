from typing import Dict, List

from app.services.website_scanner.website_crawler import PageExtractor


def _finding(fid: str, title: str, severity: str, url: str, description: str, evidence: str, recommendation: str) -> Dict[str, str]:
    return {
        "id": fid,
        "title": title,
        "category": "Accessibility",
        "severity": severity,
        "affected_url": url,
        "description": description,
        "evidence": evidence,
        "recommendation": recommendation,
    }


def analyze_accessibility(url: str, parsed: PageExtractor) -> List[Dict[str, str]]:
    findings: List[Dict[str, str]] = []

    if not parsed.html_lang:
        findings.append(
            _finding(
                "A11Y-001",
                "Missing document language attribute",
                "Medium",
                url,
                "The <html> element does not specify a lang attribute for screen readers.",
                "<html> missing lang=\"...\"",
                "Add lang=\"en\" (or the page's primary ISO language code) to the <html> tag.",
            )
        )

    missing_alt = [img.get("src") or "(inline)" for img in parsed.images if img.get("alt") is None]
    if missing_alt:
        findings.append(
            _finding(
                "A11Y-002",
                f"{len(missing_alt)} image(s) missing alt attribute",
                "Medium",
                url,
                "Images without alt attributes are inaccessible to screen reader users.",
                ", ".join(missing_alt[:4]),
                "Add descriptive alt=\"...\" text, or alt=\"\" for purely decorative images.",
            )
        )

    unlabeled = []
    for inp in parsed.inputs:
        has_id_label = bool(inp.get("id") and inp["id"] in parsed.label_for_ids)
        has_aria = bool((inp.get("aria_label") or "").strip() or (inp.get("aria_labelledby") or "").strip())
        if not has_id_label and not has_aria:
            unlabeled.append(inp.get("name") or inp.get("id") or inp.get("type") or "input")
    if unlabeled:
        findings.append(
            _finding(
                "A11Y-003",
                f"{len(unlabeled)} form field(s) missing accessible label",
                "High",
                url,
                "Form controls without a <label for=\"...\"> or aria-label are hard to navigate with assistive technology.",
                f"Fields: {', '.join(unlabeled[:5])}",
                "Associate a <label for=\"id\"> element or add aria-label to every form input.",
            )
        )

    empty_buttons = [b for b in parsed.buttons if not b["text"] and not b["aria_label"] and not b["title"]]
    if empty_buttons:
        findings.append(
            _finding(
                "A11Y-004",
                f"{len(empty_buttons)} button(s) without accessible name",
                "Medium",
                url,
                "Icon-only buttons without text, title, or aria-label cannot be announced clearly.",
                f"Count: {len(empty_buttons)}",
                "Add visible text or an aria-label attribute describing the button action.",
            )
        )

    # Check heading level skips (e.g., h1 -> h3)
    prev_lvl = 0
    skips: List[str] = []
    for lvl, _ in parsed.headings:
        if prev_lvl > 0 and lvl > prev_lvl + 1:
            skips.append(f"h{prev_lvl} → h{lvl}")
        prev_lvl = lvl
    if skips:
        findings.append(
            _finding(
                "A11Y-005",
                "Heading hierarchy skips level(s)",
                "Low",
                url,
                "Skipping heading levels can confuse screen-reader outline navigation.",
                ", ".join(skips[:4]),
                "Order headings sequentially (h1 → h2 → h3) without skipping levels.",
            )
        )

    if parsed.duplicate_ids:
        findings.append(
            _finding(
                "A11Y-006",
                "Duplicate HTML element IDs",
                "Medium",
                url,
                "Duplicate id values break label associations, ARIA references, and DOM queries.",
                ", ".join(parsed.duplicate_ids[:5]),
                "Ensure every element id attribute is unique within the document.",
            )
        )

    return findings
