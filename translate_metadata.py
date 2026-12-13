#!/usr/bin/env python3
"""Generate language metadata using the same Google translator as the book."""

import argparse
import html
import json
import re
import urllib.request
from pathlib import Path

from translate_html_1p import Translator, write_text_atomic

ROOT = Path(__file__).resolve().parent
RUSSIAN = re.compile(r"[А-Яа-яЁё]")
VALUES = re.compile(r'(?<=>)[^<>]+(?=<)|(?<=")[^"]+(?=")')


def build_metadata(code, translate, base_url):
    template = json.loads((ROOT / "translations" / "en.metadata.json").read_text(encoding="utf-8"))
    cache = {}

    def translate_text(text):
        if text not in cache:
            result = translate(html.unescape(text)).strip()
            if not result:
                raise ValueError("empty translation for: " + text)
            cache[text] = result
        return cache[text]

    replacements = []
    untranslated = []
    for pair in template["replacements"]:
        source = pair["source"]
        target = source
        if source.startswith("<script>window.SITE_UI = "):
            prefix = "<script>window.SITE_UI = "
            values = json.loads(source[len(prefix):-len(";</script>")])
            values["lang"] = code
            for key in ("loadError", "themeToDark", "themeToLight"):
                original = values[key]
                values[key] = translate_text(original)
                if values[key] == html.unescape(original):
                    untranslated.append(original)
            target = prefix + json.dumps(values, ensure_ascii=False, separators=(",", ":")) + ";</script>"
        elif RUSSIAN.search(source):
            def replace_value(match):
                value = match.group()
                if not RUSSIAN.search(value):
                    return value
                translated = translate_text(value)
                if translated == html.unescape(value):
                    untranslated.append(value)
                if source.startswith('"'):
                    return json.dumps(translated, ensure_ascii=False)[1:-1]
                return html.escape(translated, quote=True)
            target = VALUES.sub(replace_value, source)
        else:
            target = target.replace('lang="ru"', 'lang="%s"' % code)
            target = target.replace('"inLanguage":"ru"', '"inLanguage":"%s"' % code)
            target = target.replace(base_url + "ru/", base_url + code + "/")
            target = target.replace("og-ru.png", "og-en.png")
            if 'property="og:locale"' in source:
                # Omit an unknown regional locale rather than invent one.
                target = ""
        # Cyrillic letters are normal in many target languages (uk, ky, mk...),
        # so only an echo of the Russian source counts as a failed translation.
        if untranslated or (RUSSIAN.search(target) and target == source):
            raise ValueError("Russian text remains in metadata: "
                             + (untranslated[0] if untranslated else source))
        replacements.append({"source": source, "target": target})
    return {"version": 1, "language": code, "source": "ru", "replacements": replacements}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", required=True)
    parser.add_argument("--pause", type=float, default=5.0)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z]{2,3}(?:-[A-Za-z0-9]+)*", args.lang) or args.lang in ("ru", "en", "es"):
        parser.error("invalid or existing language")
    path = ROOT / "translations" / (args.lang + ".metadata.json")
    if path.exists():
        raise FileExistsError(path)
    registry = json.loads((ROOT / "languages.json").read_text(encoding="utf-8"))
    translator = Translator(urllib.request.build_opener(), "ru", args.lang, args.pause, 0)
    def translate(text):
        # Translator.run expects an HTML fragment and returns escaped HTML.
        return html.unescape(translator.run(html.escape(text)))
    metadata = build_metadata(args.lang, translate, registry["base_url"])
    write_text_atomic(str(path), json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
