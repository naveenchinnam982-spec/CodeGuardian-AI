from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse


class PageExtractor(HTMLParser):
    """Safe passive HTML parser extracting SEO, accessibility, functionality, and resource signals."""

    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.html_lang: Optional[str] = None
        self.title: str = ""
        self._in_title = False
        self.meta_description: Optional[str] = None
        self.viewport: Optional[str] = None
        self.canonical: Optional[str] = None
        self.headings: List[Tuple[int, str]] = []
        self._current_heading_level: Optional[int] = None
        self._current_heading_text: List[str] = []

        self.links: List[Dict[str, str]] = []
        self._in_anchor = False
        self._current_anchor: Optional[Dict[str, str]] = None
        self._anchor_text: List[str] = []

        self.images: List[Dict[str, Optional[str]]] = []
        self.scripts: List[Dict[str, object]] = []
        self.stylesheets: List[str] = []
        self.inputs: List[Dict[str, Optional[str]]] = []
        self.label_for_ids: set[str] = set()
        self.buttons: List[Dict[str, object]] = []
        self._in_button = False
        self._button_attrs: Dict[str, Optional[str]] = {}
        self._button_text: List[str] = []

        self.inline_event_handlers = 0
        self.inline_scripts_count = 0
        self.mixed_content_urls: List[str] = []
        self.in_head = False
        self.head_blocking_scripts: List[str] = []
        self.duplicate_ids: List[str] = []
        self._seen_ids: set[str] = set()

        self._base_scheme = urlparse(base_url).scheme

    def _abs_url(self, raw: Optional[str]) -> Optional[str]:
        if not raw:
            return None
        val = raw.strip()
        if not val or val.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
            return None
        return urljoin(self.base_url, val)

    def _track_mixed(self, abs_url: Optional[str]) -> None:
        if abs_url and self._base_scheme == "https" and abs_url.startswith("http://"):
            if abs_url not in self.mixed_content_urls:
                self.mixed_content_urls.append(abs_url)

    def handle_starttag(self, tag: str, attrs):
        t = tag.lower()
        attr_map: Dict[str, Optional[str]] = {k.lower(): v for k, v in attrs}

        for k in attr_map:
            if k.startswith("on"):
                self.inline_event_handlers += 1

        elem_id = attr_map.get("id")
        if elem_id:
            if elem_id in self._seen_ids and elem_id not in self.duplicate_ids:
                self.duplicate_ids.append(elem_id)
            self._seen_ids.add(elem_id)

        if t == "head":
            self.in_head = True
        elif t == "html":
            self.html_lang = (attr_map.get("lang") or "").strip() or None
        elif t == "title":
            self._in_title = True
        elif t == "meta":
            name = (attr_map.get("name") or "").lower()
            content = (attr_map.get("content") or "").strip()
            if name == "description" and content:
                self.meta_description = content
            elif name == "viewport" and content:
                self.viewport = content
        elif t == "link":
            rel = (attr_map.get("rel") or "").lower()
            href = self._abs_url(attr_map.get("href"))
            if "canonical" in rel and href:
                self.canonical = href
            if "stylesheet" in rel and href:
                self.stylesheets.append(href)
                self._track_mixed(href)
        elif t == "script":
            src = self._abs_url(attr_map.get("src"))
            is_async = "async" in attr_map
            is_defer = "defer" in attr_map
            script_type = (attr_map.get("type") or "").lower()
            if src:
                self.scripts.append({"src": src, "async": is_async, "defer": is_defer, "in_head": self.in_head})
                self._track_mixed(src)
                if self.in_head and not is_async and not is_defer and script_type != "module":
                    self.head_blocking_scripts.append(src)
            else:
                self.inline_scripts_count += 1
        elif t == "img":
            src = self._abs_url(attr_map.get("src"))
            self.images.append({"src": src, "alt": attr_map.get("alt")})
            self._track_mixed(src)
        elif t == "a":
            href = self._abs_url(attr_map.get("href"))
            self._in_anchor = True
            self._current_anchor = {"href": href or "", "aria_label": attr_map.get("aria-label") or ""}
            self._anchor_text = []
            if href:
                self._track_mixed(href)
        elif t in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._current_heading_level = int(t[1])
            self._current_heading_text = []
        elif t == "label":
            lbl_for = attr_map.get("for")
            if lbl_for:
                self.label_for_ids.add(lbl_for)
        elif t in {"input", "select", "textarea"}:
            itype = (attr_map.get("type") or "text").lower()
            if itype not in {"hidden", "submit", "button", "reset", "image"}:
                self.inputs.append(
                    {
                        "tag": t,
                        "type": itype,
                        "id": attr_map.get("id"),
                        "name": attr_map.get("name"),
                        "aria_label": attr_map.get("aria-label"),
                        "aria_labelledby": attr_map.get("aria-labelledby"),
                    }
                )
        elif t == "button":
            self._in_button = True
            self._button_attrs = attr_map
            self._button_text = []

    def handle_endtag(self, tag: str):
        t = tag.lower()
        if t == "head":
            self.in_head = False
        elif t == "title":
            self._in_title = False
        elif t == "a" and self._in_anchor:
            if self._current_anchor is not None:
                self._current_anchor["text"] = " ".join(self._anchor_text).strip()
                self.links.append(self._current_anchor)
            self._in_anchor = False
            self._current_anchor = None
        elif t in {"h1", "h2", "h3", "h4", "h5", "h6"} and self._current_heading_level:
            self.headings.append((self._current_heading_level, " ".join(self._current_heading_text).strip()))
            self._current_heading_level = None
        elif t == "button" and self._in_button:
            self.buttons.append(
                {
                    "text": " ".join(self._button_text).strip(),
                    "aria_label": (self._button_attrs.get("aria-label") or "").strip(),
                    "title": (self._button_attrs.get("title") or "").strip(),
                }
            )
            self._in_button = False

    def handle_data(self, data: str):
        if self._in_title:
            self.title += data
        if self._current_heading_level:
            self._current_heading_text.append(data.strip())
        if self._in_anchor:
            self._anchor_text.append(data.strip())
        if self._in_button:
            self._button_text.append(data.strip())


def parse_page_html(html: str, base_url: str) -> PageExtractor:
    parser = PageExtractor(base_url)
    parser.feed(html or "")
    parser.title = " ".join(parser.title.split()).strip()
    return parser


def is_same_origin(base_url: str, target_url: str) -> bool:
    p1 = urlparse(base_url)
    p2 = urlparse(target_url)
    return (p1.hostname or "").lower() == (p2.hostname or "").lower()
