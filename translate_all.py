#!/usr/bin/env python3
"""Translate the site into every language listed in languages.txt.

The driver only adds a language to languages.json after its metadata and page
are ready, so an interrupted run never leaves a half-published registry. Run it
again after an interruption: finished languages are skipped automatically.
"""

import argparse
import html
import json
import os
import sys
import traceback
import urllib.request
from pathlib import Path

import sync_languages
import translate_html_1p as page
from language_registry import load_registry
from translate_metadata import build_metadata

ROOT = Path(__file__).resolve().parent
LIST = ROOT / "languages.txt"
REGISTRY = ROOT / "languages.json"
# The Google endpoint answers HTTP 400 for these codes.
UNSUPPORTED = {"pcm", "nan", "hak", "hne"}
FINISHED = ("en", "es", "fr", "zh-CN")


def log(message):
    print(message, flush=True)


def read_languages():
    result = []
    for line in LIST.read_text(encoding="utf-8-sig").splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[0].strip():
            result.append((parts[0].strip(), parts[1].strip()))
    return result


def metadata_pairs(metadata):
    return [(item["source"], item["target"]) for item in metadata["replacements"]]


def load_registry_data():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def save_registry_data(data):
    page.write_text_atomic(str(REGISTRY), json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def has_entry(code):
    return any(item["code"] == code for item in load_registry_data()["languages"])


def add_entry(code, name):
    data = load_registry_data()
    if any(item["code"] == code for item in data["languages"]):
        return False
    data["languages"].append({"code": code, "name": name, "dir": code + "/"})
    save_registry_data(data)
    return True


def remove_entry(code):
    data = load_registry_data()
    kept = [item for item in data["languages"] if item["code"] != code]
    if len(kept) != len(data["languages"]):
        data["languages"] = kept
        save_registry_data(data)


def is_done(code):
    return ((ROOT / "translations" / (code + ".json")).exists()
            and (ROOT / code / "index.html").exists())


def ensure_metadata(code, opener, pause):
    path = ROOT / "translations" / (code + ".metadata.json")
    if path.exists():
        return metadata_pairs(json.loads(path.read_text(encoding="utf-8")))
    data = load_registry_data()
    metadata = build_metadata(
        code,
        lambda text: html.unescape(page.translate_one(opener, text, "ru", code)),
        data["base_url"],
    )
    page.write_text_atomic(str(path), json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    return metadata_pairs(metadata)


def native_name(russian_name, code, opener):
    name = html.unescape(page.translate_one(opener, russian_name, "ru", code)).strip()
    return name or russian_name


def process(code, russian_name, pause):
    opener = urllib.request.build_opener()
    page.REPLACEMENTS[code] = ensure_metadata(code, opener, pause)
    added = add_entry(code, native_name(russian_name, code, opener))
    try:
        page.translate_page(str(ROOT), "ru", code, pause, True)
        sync_languages.main()
    except BaseException:
        if added:
            remove_entry(code)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pause", type=float, default=page.PAUSE)
    parser.add_argument("--only", nargs="*", help="process only these codes")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    languages = read_languages()
    codes = {code for code, _ in languages}
    registry_codes = {item["code"] for item in load_registry_data()["languages"]}
    unknown = registry_codes - codes
    if unknown:
        raise SystemExit("registry contains codes missing from languages.txt: "
                         + ", ".join(sorted(unknown)))

    todo = []
    for code, name in languages:
        if args.only and code not in args.only:
            continue
        if code in UNSUPPORTED:
            log("[%s] skipped: not supported by the Google endpoint" % code)
            continue
        if code == "ru" or code in FINISHED or is_done(code):
            continue
        todo.append((code, name))
    log("%d languages to translate" % len(todo))
    if args.dry_run:
        log(", ".join(code for code, _ in todo))
        return

    failures = []
    for index, (code, name) in enumerate(todo, 1):
        log("[%d/%d] %s" % (index, len(todo), code))
        try:
            process(code, name, args.pause)
        except BaseException as exc:
            failures.append(code)
            log("[%s] FAILED: %s" % (code, exc))
            traceback.print_exc()
    if failures:
        log("failed: " + ", ".join(failures))
        raise SystemExit(1)
    log("all languages translated")


if __name__ == "__main__":
    main()
