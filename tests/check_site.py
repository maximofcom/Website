#!/usr/bin/env python3
"""Check the static pages without third-party dependencies."""

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from language_registry import load_registry, replace_js_registry, urls

REGISTRY = load_registry()
PAGES = {item["dir"] + "index.html": item["code"] for item in REGISTRY["languages"]}
CANONICAL = urls(REGISTRY)
ALTERNATES = {**CANONICAL, "x-default": CANONICAL[REGISTRY["default"]]}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.errors = []
        self.links = []
        self.controls = []
        self.chapters = set()
        self.alternates = {}
        self.canonical = None
        self.lang = None
        self.og_url = None
        self.json_ld = []
        self.in_json = False
        self.json_text = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if "id" in a:
            if a["id"] in self.ids:
                self.errors.append("duplicate id: " + a["id"])
            self.ids.add(a["id"])
            if tag == "article" and re.fullmatch(r"chapter-\d+", a["id"]):
                self.chapters.add(a["id"])
        if "aria-controls" in a:
            self.controls.extend(a["aria-controls"].split())
        if tag == "img" and "alt" not in a:
            self.errors.append("image without alt")
        if tag in ("a", "link") and a.get("href"):
            self.links.append(a["href"])
        if tag in ("img", "script") and a.get("src"):
            self.links.append(a["src"])
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        if tag == "link" and a.get("rel") == "alternate" and a.get("hreflang"):
            self.alternates[a["hreflang"]] = a.get("href")
        if tag == "meta" and a.get("property") == "og:url":
            self.og_url = a.get("content")
        if tag == "script" and a.get("type") == "application/ld+json":
            self.in_json = True
            self.json_text = ""

    def handle_data(self, data):
        if self.in_json:
            self.json_text += data

    def handle_endtag(self, tag):
        if tag == "script" and self.in_json:
            self.in_json = False
            try:
                self.json_ld.append(json.loads(self.json_text))
            except json.JSONDecodeError as exc:
                self.errors.append("invalid JSON-LD: " + str(exc))


def check():
    errors = []
    chapters = {}
    from translate_html_1p import SEGMENT, hash_of, build_page
    source = (ROOT / "ru/index.html").read_text(encoding="utf-8")
    source_matches = list(SEGMENT.finditer(source))
    hashes = {m.group("id"): hash_of(m.group("body")) for m in source_matches}
    if not hashes:
        errors.append("ru/index.html: no TXT segments")
    if len(hashes) != len(source_matches):
        errors.append("ru/index.html: duplicate TXT segment IDs")
    for name, lang in PAGES.items():
        path = ROOT / name
        page = Page()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"{name}: {exc}")
            continue
        page.feed(text)
        matches = list(SEGMENT.finditer(text))
        marked = {m.group("id"): m.group("hash") for m in matches}
        if len(marked) != len(matches):
            page.errors.append("duplicate TXT segment IDs")
        missing = hashes.keys() - marked.keys()
        extra = marked.keys() - hashes.keys()
        stale = {key for key in hashes.keys() & marked.keys()
                 if marked[key] != hashes[key]}
        for label, ids in (("missing", missing), ("extra", extra), ("stale hash", stale)):
            if ids:
                page.errors.append(f"{label} TXT segments: " + ", ".join(sorted(ids)))
        if page.lang != lang:
            page.errors.append("wrong HTML language")
        if page.canonical != CANONICAL[lang] or page.og_url != CANONICAL[lang]:
            page.errors.append("incorrect canonical or og:url")
        if page.alternates != ALTERNATES:
            page.errors.append("incorrect hreflang links")
        if not page.json_ld or page.json_ld[0].get("inLanguage") != lang:
            page.errors.append("missing or incorrect Book JSON-LD language")
        for target in page.controls:
            if target not in page.ids:
                page.errors.append("missing aria-controls target: " + target)
        for link in page.links:
            url = urlsplit(link)
            if url.scheme or url.netloc or url.path.startswith("/"):
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not target.is_relative_to(ROOT.resolve()):
                page.errors.append("local link escapes site root: " + link)
            elif not target.exists():
                page.errors.append("missing local link: " + link)
            elif target == path and url.fragment and unquote(url.fragment) not in page.ids:
                page.errors.append("missing anchor: " + link)
        chapters[name] = page.chapters
        errors.extend(f"{name}: {error}" for error in page.errors)
    expected = chapters.get("ru/index.html", set())
    for name, found in chapters.items():
        if found != expected:
            errors.append(f"{name}: chapter IDs differ from Russian page")
    for lang in CANONICAL.keys() - {REGISTRY["source"]}:
        try:
            build_page(str(ROOT), lang, check=True)
        except (ValueError, OSError, KeyError) as exc:
            errors.append(f"{lang}: build verification failed: {exc}")
    try:
        tree = ET.parse(ROOT / "sitemap.xml")
        urls = {el.text for el in tree.findall("{*}url/{*}loc")}
        if urls != set(CANONICAL.values()):
            errors.append("sitemap.xml: URLs differ from canonical pages")
    except (ET.ParseError, OSError) as exc:
        errors.append(f"sitemap.xml: {exc}")
    js = (ROOT / "assets/js/langs.js").read_text(encoding="utf-8")
    if replace_js_registry(js, REGISTRY) != js:
        errors.append("assets/js/langs.js: language registry is out of date")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"OK: {len(PAGES)} pages, {len(expected)} chapters, {len(hashes)} TXT segments per page, sitemap")
    return 0


if __name__ == "__main__":
    sys.exit(check())
