"""Comprehensive QA Audit for WhatTimeIsItIn static build."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent
SITE_URL = "https://whattimeisitin.maharashtraboardsolutions.net"


class PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.theme = None
        self.in_title = False
        self.in_h1 = False
        self.in_h2 = False
        self.in_h3 = False
        self.in_script = False
        self.script_type = ""
        self.in_style = False
        self.in_body = False
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.h2_list: list[str] = []
        self.h3_list: list[str] = []
        self._cur_heading: list[str] = []
        self.meta_desc = None
        self.canonical = None
        self.links: list[str] = []
        self.assets: list[str] = []
        self.json_ld_blocks: list[str] = []
        self._cur_json_ld: list[str] = []
        self.body_text_parts: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = dict(attrs)
        if "id" in attr and attr["id"]:
            self.ids.add(attr["id"])
        if tag == "html":
            self.lang = attr.get("lang")
            self.theme = attr.get("data-theme")
        elif tag == "body":
            self.in_body = True
        elif tag == "title":
            self.in_title = True
        elif tag == "h1":
            self.in_h1 = True
        elif tag == "h2":
            self.in_h2 = True
            self._cur_heading = []
        elif tag == "h3":
            self.in_h3 = True
            self._cur_heading = []
        elif tag == "meta":
            if (attr.get("name") or "").lower() == "description":
                self.meta_desc = attr.get("content")
        elif tag == "link":
            rel = (attr.get("rel") or "").lower().split()
            href = attr.get("href")
            if "canonical" in rel and href:
                self.canonical = href
            elif href:
                self.assets.append(href)
        elif tag == "script":
            self.in_script = True
            self.script_type = (attr.get("type") or "").lower()
            src = attr.get("src")
            if src:
                self.assets.append(src)
            if self.script_type == "application/ld+json":
                self._cur_json_ld = []
        elif tag == "style":
            self.in_style = True
        elif tag == "a":
            href = attr.get("href")
            if href:
                self.links.append(href)
        elif tag == "img":
            src = attr.get("src")
            if src:
                self.assets.append(src)

    def handle_endtag(self, tag: str) -> None:
        if tag == "body":
            self.in_body = False
        elif tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_h1 = False
        elif tag == "h2":
            self.in_h2 = False
            self.h2_list.append("".join(self._cur_heading).strip())
        elif tag == "h3":
            self.in_h3 = False
            self.h3_list.append("".join(self._cur_heading).strip())
        elif tag == "script":
            if self.script_type == "application/ld+json":
                self.json_ld_blocks.append("".join(self._cur_json_ld))
            self.in_script = False
            self.script_type = ""
        elif tag == "style":
            self.in_style = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1:
            self.h1_parts.append(data)
        if self.in_h2 or self.in_h3:
            self._cur_heading.append(data)
        if self.in_script:
            if self.script_type == "application/ld+json":
                self._cur_json_ld.append(data)
            return
        if self.in_style:
            return
        if self.in_body:
            self.body_text_parts.append(data)


def sha8(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


def resolve_local_path(url_path: str) -> Path | None:
    clean = url_path.split("?", 1)[0].split("#", 1)[0]
    if not clean or clean.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
        return None
    rel = clean.lstrip("/")
    if not rel:
        return ROOT / "index.html"
    candidate = ROOT / rel
    if candidate.is_file():
        return candidate
    if (candidate / "index.html").is_file():
        return candidate / "index.html"
    return candidate  # missing


def main() -> int:
    errors: list[str] = []

    # 1. Check required root files
    required_root = ["CNAME", "ads.txt", "robots.txt", "llms.txt", "site.webmanifest", "sitemap.xml", "sw.js", "favicon.ico"]
    for rf in required_root:
        if not (ROOT / rf).is_file():
            errors.append(f"Missing root file: {rf}")

    if (ROOT / "CNAME").is_file():
        cname_val = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
        if cname_val != "whattimeisitin.maharashtraboardsolutions.net":
            errors.append(f"Unexpected CNAME: {cname_val}")

    if (ROOT / "robots.txt").is_file():
        rob = (ROOT / "robots.txt").read_text(encoding="utf-8")
        for bot in ["Googlebot", "GPTBot", "ClaudeBot", "PerplexityBot", f"Sitemap: {SITE_URL}/sitemap.xml"]:
            if bot not in rob:
                errors.append(f"robots.txt missing {bot}")

    # 2. Compute expected SHA-256 asset hashes
    expected_hashes: dict[str, str] = {}
    for asset_rel in [
        "assets/css/styles.css",
        "assets/js/locations-data.js",
        "assets/js/clock-engine.js",
        "assets/js/clock-ui.js",
    ]:
        p = ROOT / asset_rel
        if not p.is_file():
            errors.append(f"Missing asset: {asset_rel}")
        else:
            expected_hashes["/" + asset_rel] = sha8(p)

    # Check sw.js ASSET_VER
    if (ROOT / "sw.js").is_file():
        sw_text = (ROOT / "sw.js").read_text(encoding="utf-8")
        if "ASSET_VER" not in sw_text:
            errors.append("sw.js missing ASSET_VER")

    # 3. Parse sitemap.xml
    sitemap_urls: set[str] = set()
    if (ROOT / "sitemap.xml").is_file():
        try:
            tree = ET.parse(ROOT / "sitemap.xml")
            root_el = tree.getroot()
            ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            for loc in root_el.findall(".//sm:loc", ns):
                if loc.text:
                    sitemap_urls.add(loc.text.strip())
        except ET.ParseError as exc:
            errors.append(f"Invalid sitemap.xml: {exc}")

    # 4. Scan all HTML files
    html_files = sorted(ROOT.rglob("*.html"))
    if not html_files:
        errors.append("No HTML files found!")

    seen_titles: dict[str, Path] = {}
    seen_descs: dict[str, Path] = {}
    seen_h1s: dict[str, Path] = {}
    page_canonicals: set[str] = set()
    time_pages_checked = 0
    home_word_count = 0

    for html_path in html_files:
        rel_str = html_path.relative_to(ROOT).as_posix()
        raw = html_path.read_text(encoding="utf-8")

        # Forbidden non-English directories check
        first_seg = rel_str.split("/")[0]
        if first_seg in {"hi", "es", "fr", "de", "ar", "pt", "ja", "zh"}:
            errors.append(f"Non-English folder found: {rel_str}")

        parser = PageInspector()
        parser.feed(raw)

        if parser.lang != "en":
            errors.append(f"{rel_str}: <html lang> is {parser.lang!r}, expected 'en'")
        if parser.theme != "day":
            errors.append(f"{rel_str}: <html data-theme> is {parser.theme!r}, expected 'day'")

        title = "".join(parser.title_parts).strip()
        h1 = "".join(parser.h1_parts).strip()
        desc = (parser.meta_desc or "").strip()
        body_text = " ".join(" ".join(parser.body_text_parts).split())

        if not title:
            errors.append(f"{rel_str}: Missing <title>")
        elif title in seen_titles:
            errors.append(f"{rel_str}: Duplicate <title> with {seen_titles[title].relative_to(ROOT)}")
        else:
            seen_titles[title] = html_path

        if not desc:
            errors.append(f"{rel_str}: Missing <meta name='description'>")
        elif desc in seen_descs:
            errors.append(f"{rel_str}: Duplicate meta description with {seen_descs[desc].relative_to(ROOT)}")
        else:
            seen_descs[desc] = html_path

        if not h1:
            errors.append(f"{rel_str}: Missing <h1>")
        elif h1 in seen_h1s:
            errors.append(f"{rel_str}: Duplicate <h1> with {seen_h1s[h1].relative_to(ROOT)}")
        else:
            seen_h1s[h1] = html_path

        # Forbidden strings in visible text, title, description, headings
        check_text = "\n".join([title, desc, h1, body_text])
        if "\u2014" in check_text:
            errors.append(f"{rel_str}: Contains em-dash (\\u2014)")
        if "--" in check_text:
            errors.append(f"{rel_str}: Contains double hyphen ('--')")
        if "direct answer:" in check_text.lower():
            errors.append(f"{rel_str}: Contains forbidden 'Direct Answer:'")
        if "maharashtra, india" in check_text.lower():
            errors.append(f"{rel_str}: Contains forbidden 'Maharashtra, India'")

        for h in parser.h2_list + parser.h3_list:
            if re.search(r"\bguide\b", h, flags=re.I):
                errors.append(f"{rel_str}: H2/H3 contains forbidden word 'Guide': {h!r}")

        # Canonical check
        if not parser.canonical:
            errors.append(f"{rel_str}: Missing <link rel='canonical'>")
        else:
            page_canonicals.add(parser.canonical)
            if parser.canonical not in sitemap_urls:
                errors.append(f"{rel_str}: Canonical {parser.canonical} not in sitemap.xml")

        # JSON-LD check
        if not parser.json_ld_blocks:
            errors.append(f"{rel_str}: Missing JSON-LD block")
        parsed_graphs: list[dict] = []
        for idx, block in enumerate(parser.json_ld_blocks):
            try:
                obj = json.loads(block)
                parsed_graphs.append(obj)
                block_str = json.dumps(obj, ensure_ascii=False)
                if "\u2014" in block_str or "--" in block_str:
                    errors.append(f"{rel_str}: JSON-LD #{idx} contains em-dash or '--'")
            except json.JSONDecodeError as exc:
                errors.append(f"{rel_str}: Invalid JSON-LD #{idx}: {exc}")

        # Local link & asset resolution + ?v= hash verification
        for href in parser.links:
            target = resolve_local_path(href)
            if target is not None and not target.exists():
                errors.append(f"{rel_str}: Broken local href {href!r}")

        for asset_url in parser.assets:
            target = resolve_local_path(asset_url)
            if target is not None and not target.exists():
                errors.append(f"{rel_str}: Broken local asset {asset_url!r}")
            base_asset = asset_url.split("?", 1)[0]
            if base_asset in expected_hashes:
                exp_v = expected_hashes[base_asset]
                if f"?v={exp_v}" not in asset_url:
                    errors.append(f"{rel_str}: Asset {asset_url!r} missing expected ?v={exp_v}")

        # Page-specific checks
        if rel_str == "index.html":
            home_word_count = len(body_text.split())
            if home_word_count < 2000:
                errors.append(f"Homepage word count too low: {home_word_count} < 2000")
            for req_id in ["clock-workbench", "city-search-input", "time-scrubber", "world-map-svg", "pinned-clocks-grid", "nav-start-btn", "theme-toggle"]:
                if req_id not in parser.ids:
                    errors.append(f"index.html missing required #{req_id}")

        if rel_str in ("countries/index.html", "cities/index.html"):
            dir_words = len(body_text.split())
            if dir_words < 1200:
                errors.append(f"{rel_str}: Directory word count too low: {dir_words} < 1200")
            if len(parser.h2_list) < 2:
                errors.append(f"{rel_str}: Expected at least 2 <h2> sections, got {len(parser.h2_list)}")

        if rel_str.startswith("time/"):
            time_pages_checked += 1
            loc_words = len(body_text.split())
            if loc_words < 1100:
                errors.append(f"{rel_str}: Word count too thin ({loc_words} < 1100)")
            if len(parser.h2_list) < 6:
                errors.append(f"{rel_str}: Expected >= 6 <h2> sections, got {len(parser.h2_list)}")
            for req_id in ["clock-workbench", "hero-clock-card", "time-scrubber", "world-map-svg", "terminator-night"]:
                if req_id not in parser.ids:
                    errors.append(f"{rel_str}: Missing required #{req_id}")
            has_place_geo = False
            for g in parsed_graphs:
                items = g.get("@graph", [g]) if isinstance(g, dict) else []
                for it in items:
                    if isinstance(it, dict) and it.get("@type") == "Place":
                        geo = it.get("geo") or {}
                        if geo.get("@type") == "GeoCoordinates" and "latitude" in geo and "longitude" in geo:
                            has_place_geo = True
            if not has_place_geo:
                errors.append(f"{rel_str}: Missing Place + GeoCoordinates in JSON-LD")

    # Sitemap vs canonicals bidirectional check
    extra_in_sitemap = sitemap_urls - page_canonicals
    if extra_in_sitemap:
        errors.append(f"Sitemap contains {len(extra_in_sitemap)} URLs with no matching canonical HTML: {sorted(extra_in_sitemap)[:5]}")

    print(
        f"QA_AUDIT_SUMMARY html_files={len(html_files)} time_pages={time_pages_checked} "
        f"sitemap_urls={len(sitemap_urls)} home_words={home_word_count} ERRORS: {len(errors)}"
    )
    if errors:
        for e in errors[:50]:
            print(f"ERROR: {e}")
        if len(errors) > 50:
            print(f"... and {len(errors) - 50} more errors")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
