#!/usr/bin/env python3
"""Generate navigation, hreflang, and sitemap from languages.json."""

from pathlib import Path
from language_registry import load_registry, replace_js_registry, replace_navigation, sitemap
from translate_html_1p import (REPLACEMENTS, load_translations, read_text, render_page,
                               source_path, target_path, write_text_atomic)

ROOT = Path(__file__).resolve().parent


def main():
    registry = load_registry()
    source_lang = registry["source"]
    if source_lang != "ru":
        raise ValueError("the current translator requires the Russian source")
    langs = [item["code"] for item in registry["languages"] if item["code"] != source_lang]
    unsupported = set(langs) - set(REPLACEMENTS)
    if unsupported:
        raise ValueError("translation metadata is not ready for: " + ", ".join(sorted(unsupported)))

    source_file = source_path(str(ROOT))
    source = replace_navigation(read_text(source_file), registry, source_lang)
    js_file = str(ROOT / "assets" / "js" / "langs.js")
    generated = {
        source_file: source,
        js_file: replace_js_registry(read_text(js_file), registry),
        str(ROOT / "sitemap.xml"): sitemap(registry),
    }
    # Check every translation before changing any published file.
    for lang in langs:
        generated[target_path(str(ROOT), lang)] = render_page(
            source, lang, load_translations(str(ROOT), lang))
    for path, content in generated.items():
        if not Path(path).exists() or read_text(path) != content:
            write_text_atomic(path, content)
            print("updated", path)
    print("language metadata synchronized")


if __name__ == "__main__":
    main()
