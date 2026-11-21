#!/usr/bin/env python3
"""Minimal DOCX translation: exactly one paragraph per request.

  * every paragraph with real letters is sent as a single request;
  * a fixed pause between requests (default 10 s);
  * no markers, no batching, no alignment guessing, no retries;
  * any error aborts the run; the output file is written only after the whole
    document succeeded, so a failure never leaves a broken docx.

Usage:
    python translate_1p.py Ru051126.docx --lang tr
"""

import argparse
import html
import os
import re
import sys
import time
import zipfile

from lxml import etree
import requests

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W_T = f"{{{W_NS}}}t"
W_P = f"{{{W_NS}}}p"

# translate.googleapis.com/translate_a/single answers 429 from this network,
# while the Chrome dictionary endpoint still works and keeps newlines intact.
END_POINT = "https://clients5.google.com/translate_a/t"
END_PARAMS = {"client": "dict-chrome-ex"}
TEXT_PARTS = re.compile(r"^word/(document|header\d*|footer\d*)\.xml$")
HAS_LETTERS = re.compile(r"[^\W\d_]", re.UNICODE)

PAUSE = 10.0


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def has_text(p):
    return any((t.text or "").strip() for t in p.iter(W_T))


def para_text(p):
    return "".join(t.text or "" for t in p.iter(W_T))


def set_para_text(p, new_text):
    """Write the translation into the first w:t, blank the rest."""
    ts = list(p.iter(W_T))
    if not ts:
        return
    ts[0].text = new_text
    ts[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    for t in ts[1:]:
        t.text = ""


def translate_one(session, text, src, dst):
    """One request for one paragraph. Returns the translated string."""
    r = session.post(
        END_POINT,
        params=dict(END_PARAMS, sl=src, tl=dst),
        data={"q": text},
        timeout=60,
    )
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict):
        return "".join(s.get("trans", "") for s in data.get("sentences", []))
    if isinstance(data, list) and data and isinstance(data[0], list):
        return "".join(seg[0] for seg in data[0] if seg and seg[0])
    return "".join(x for x in data if isinstance(x, str))


def process_part(xml_bytes, src, dst, session, counter):
    parser = etree.XMLParser(resolve_entities=False, remove_blank_text=False)
    root = etree.fromstring(xml_bytes, parser)

    paras = [p for p in root.iter(W_P) if has_text(p)]
    targets = [p for p in paras if HAS_LETTERS.search(para_text(p))]
    log(f"  {len(paras)} paragraphs, {len(targets)} to translate")

    for p in targets:
        if counter["sent"]:
            time.sleep(PAUSE)
        counter["sent"] += 1
        if counter["sent"] % 10 == 0 or counter["sent"] == 1:
            log(f"  paragraph {counter['sent']}/{counter['total']}")
        reply = translate_one(session, para_text(p), src, dst)
        set_para_text(p, html.unescape(reply.strip()))

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                          standalone=True)


def count_targets(path):
    total = 0
    with zipfile.ZipFile(path) as zin:
        for name in zin.namelist():
            if not TEXT_PARTS.match(name):
                continue
            parser = etree.XMLParser(resolve_entities=False)
            root = etree.fromstring(zin.read(name), parser)
            for p in root.iter(W_P):
                if has_text(p) and HAS_LETTERS.search(para_text(p)):
                    total += 1
    return total


def translate_docx(path, lang, src):
    base, ext = os.path.splitext(path)
    out_path = f"{base}_{lang}{ext}"

    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
        )
    })

    counter = {"sent": 0, "total": count_targets(path)}
    eta = counter["total"] * PAUSE / 60
    log(f"[{lang}] {counter['total']} requests, ~{eta:.0f} min of pauses alone")

    with zipfile.ZipFile(path) as zin:
        names = zin.namelist()
        contents = {}
        for name in names:
            data = zin.read(name)
            if TEXT_PARTS.match(name):
                log(f"[{lang}] {name}")
                contents[name] = process_part(data, src, lang, session, counter)
            else:
                contents[name] = data

        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zout:
            for name in names:
                zout.writestr(name, contents[name])

    log(f"[{lang}] done, {counter['sent']} requests -> {out_path}")
    return out_path


def main():
    global PAUSE

    ap = argparse.ArgumentParser(
        description="Translate a DOCX one paragraph per request")
    ap.add_argument("docx")
    ap.add_argument("--lang", required=True, help="target language code")
    ap.add_argument("--src", default="ru", help="source language (default: ru)")
    ap.add_argument("--pause", type=float, default=10.0,
                    help="seconds between requests (default 10)")
    args = ap.parse_args()

    PAUSE = args.pause
    if not os.path.isfile(args.docx):
        sys.exit(f"file not found: {args.docx}")

    out = translate_docx(args.docx, args.lang, args.src)
    print(out)


if __name__ == "__main__":
    main()
