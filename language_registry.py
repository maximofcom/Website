"""Language registry used to generate and validate static site metadata."""

import html
import json
import re
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent

# Google's endpoint answers HTTP 400 for these codes, so no page can be built.
UNSUPPORTED = frozenset({"pcm", "nan", "hak", "hne"})


def pending_codes(registry, path=ROOT / "languages.txt"):
    """Codes listed in languages.txt that have no page yet."""
    path = Path(path)
    if not path.exists():
        return []
    known = {item["code"] for item in registry["languages"]}
    result = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        parts = line.split("\t")
        code = parts[0].strip()
        if (len(parts) != 2 or not code or code in known or code in UNSUPPORTED
                or code in result or not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]+)*", code)):
            continue
        result.append(code)
    return result


def load_registry(path=ROOT / "languages.json"):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    languages = data["languages"]
    codes = [item["code"] for item in languages]
    dirs = [item["dir"] for item in languages]
    if (not languages or len(codes) != len(set(codes))
            or len(dirs) != len(set(dirs))
            or data["default"] not in codes or data["source"] not in codes
            or not data["base_url"].startswith("https://")
            or not data["base_url"].endswith("/")):
        raise ValueError("invalid language registry")
    for item in languages:
        if (not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]+)*", item["code"])
                or not isinstance(item["name"], str) or not item["name"]
                or (item["dir"] and item["dir"] != item["code"] + "/")):
            raise ValueError("invalid language: " + str(item))
    if next(item["dir"] for item in languages if item["code"] == data["default"]) != "":
        raise ValueError("default language must use the site root")
    return data


def urls(registry):
    return {item["code"]: urljoin(registry["base_url"], item["dir"])
            for item in registry["languages"]}


def seo_links(registry, current):
    links = urls(registry)
    lines = ['  <link rel="canonical" href="%s">' % links[current]]
    lines.extend('    <link rel="alternate" hreflang="%s" href="%s">' % (code, url)
                 for code, url in links.items())
    lines.append('    <link rel="alternate" hreflang="x-default" href="%s">'
                 % links[registry["default"]])
    return "\n".join(lines)


def options(registry, current):
    return "".join('<option value="%s"%s>%s</option>' % (
        item["code"], " selected" if item["code"] == current else "",
        html.escape(item["name"], quote=False)) for item in registry["languages"])


def sitemap(registry):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines.extend('  <url><loc>%s</loc></url>' % html.escape(url)
                 for url in urls(registry).values())
    return "\n".join(lines + ['</urlset>', ''])


def replace_navigation(text, registry, current):
    pattern = r'  <link rel="canonical"[^>]*>\s*(?:<link rel="alternate" hreflang="[^"]+"[^>]*>\s*)+'
    text, count = re.subn(pattern, lambda _: seo_links(registry, current) + "\n\n", text, count=1)
    if count != 1:
        raise ValueError("missing canonical/hreflang block")
    pattern = r'(<select class="lang-select js-lang-select" id="lang-select(?:-footer)?">).*?(</select>)'
    text, count = re.subn(pattern, lambda m: m.group(1) + options(registry, current) + m.group(2),
                          text, flags=re.S)
    if count != 2:
        raise ValueError("expected two language selectors")
    return text


def replace_js_registry(text, registry):
    entries = [{"code": item["code"], "name": item["name"], "dir": item["dir"]}
               for item in registry["languages"]]
    block = "  var LANGS = " + json.dumps(entries, ensure_ascii=False, indent=2) + ";"
    text, count = re.subn(r"  var LANGS = \[.*?\];", lambda _: block, text, count=1, flags=re.S)
    if count != 1:
        raise ValueError("missing JS language registry")
    text, count = re.subn(r"  var DEFAULT_LANGUAGE = '[^']+';",
                          "  var DEFAULT_LANGUAGE = '%s';" % registry["default"], text, count=1)
    if count != 1:
        raise ValueError("missing JS default language")
    pending = json.dumps(pending_codes(registry), ensure_ascii=False)
    text, count = re.subn(r"  var PENDING = \[.*?\];",
                          lambda _: "  var PENDING = " + pending + ";", text, count=1, flags=re.S)
    if count != 1:
        raise ValueError("missing JS pending language list")
    return text
