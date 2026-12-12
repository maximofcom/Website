#!/usr/bin/env python3
"""Translate marked HTML segments one by one, like translate_1p.py.

Rules copied from translate_1p.py:
  * one segment = one request;
  * fixed pause between requests (default 5 s);
  * no markers in the request, no batching, no alignment guessing, no retries;
  * any error aborts the run; output files are written only after success.

Every marker carries a hash of the last translated Russian text:

    <!-- TXT:ch1-p1:BEGIN h=ab12cd34ef567890 --> ... <!-- TXT:ch1-p1:END -->

When Russian changes, only segments with a different (or missing) hash are
retranslated. IDs removed from Russian are removed from the target pages.

Modes:
    python translate_html_1p.py --seed-source
    python translate_html_1p.py --sync-hashes --lang es
    python translate_html_1p.py --lang en
    python translate_html_1p.py --lang es --changed-only
"""

import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from language_registry import load_registry, replace_navigation

END_POINT = "https://clients5.google.com/translate_a/t"
END_PARAMS = {"client": "dict-chrome-ex"}
SEGMENT = re.compile(
    r"<!-- TXT:(?P<id>[A-Za-z0-9_-]+):BEGIN"
    r"(?:\s+h=(?P<hash>[0-9a-f]{16}))? -->"
    r"(?P<body>.*?)"
    r"<!-- TXT:(?P=id):END -->",
    re.S,
)
TAG = re.compile(r"(<[^>]+>)")
PAUSE = 5.0
BACKOFF = (20.0, 40.0, 80.0, 160.0, 300.0)


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def plain_text(fragment):
    parts = TAG.split(fragment)
    return html.unescape("".join(p for p in parts if p and not p.startswith("<")))


def hash_of(body):
    """SHA-256 of the visible text, whitespace-normalised, first 16 hex chars."""
    text = " ".join(plain_text(body).split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def begin_marker(seg_id, digest):
    return "<!-- TXT:%s:BEGIN h=%s -->" % (seg_id, digest)


def end_marker(seg_id):
    return "<!-- TXT:%s:END -->" % seg_id


def put_translation(fragment, translated):
    """Write the whole translation into the first non-italic text node.

    Text inside <mark> is left empty, so translated pages have no fake italics.
    This is the HTML equivalent of set_para_text() in translate_1p.py.
    """
    parts = TAG.split(fragment)
    depth = 0
    text_nodes = []
    for i, part in enumerate(parts):
        if part.lower().startswith("</mark"):
            depth = max(0, depth - 1)
        elif part.lower().startswith("<mark"):
            depth += 1
        elif part and not part.startswith("<"):
            text_nodes.append((i, depth))
    if not text_nodes:
        raise ValueError("segment has no text node")
    target = next((i for i, d in text_nodes if d == 0), text_nodes[0][0])
    for i, _ in text_nodes:
        parts[i] = ""
    parts[target] = html.escape(translated, quote=False)
    return "".join(parts)


def request_translation(opener, text, src, dst):
    """One request for one piece of text. Returns the translated string."""
    query = urllib.parse.urlencode(dict(END_PARAMS, sl=src, tl=dst, q=text))
    request = urllib.request.Request(
        END_POINT + "?" + query,
        data=b"",
        method="POST",
        headers={"User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0 Safari/537.36"
        )},
    )
    with opener.open(request, timeout=60) as response:
        data = json.loads(response.read().decode("utf-8"))
    if isinstance(data, dict):
        return "".join(s.get("trans", "") for s in data.get("sentences", []))
    if isinstance(data, list) and data and isinstance(data[0], list):
        return "".join(seg[0] for seg in data[0] if seg and seg[0])
    return "".join(x for x in data if isinstance(x, str))


def translate_one(opener, text, src, dst):
    """Request one segment, retrying dropped connections and empty answers."""
    error = None
    for attempt in range(len(BACKOFF) + 1):
        if attempt:
            wait = BACKOFF[attempt - 1]
            log("  retry %d after %d s: %s" % (attempt, wait, error))
            time.sleep(wait)
        try:
            result = request_translation(opener, text, src, dst).strip()
        except Exception as exc:  # network, HTTP and JSON failures are retried
            error = exc
            continue
        if result:
            return result
        error = "empty translation"
    raise RuntimeError("translation failed after retries: " + str(error))


class Translator:
    """Sequential translator: one request per call, fixed pause before each but the first."""

    def __init__(self, opener, src, dst, pause, total):
        self.opener = opener
        self.src = src
        self.dst = dst
        self.pause = pause
        self.total = total
        self.sent = 0

    def run(self, body):
        text = plain_text(body)
        if not text.strip():
            return body
        if self.sent:
            time.sleep(self.pause)
        self.sent += 1
        if self.sent == 1 or self.sent % 10 == 0:
            log("  request %d/%d" % (self.sent, self.total))
        translated = html.unescape(
            translate_one(self.opener, text, self.src, self.dst).strip()
        )
        return put_translation(body, translated)


def sub_once(text, old, new):
    if old in text:
        return text.replace(old, new, 1)
    pattern = r"\r?\n".join(re.escape(part) for part in old.split("\n"))
    match = re.search(pattern, text)
    if not match:
        raise RuntimeError("missing expected fragment: " + old[:100])
    return text[:match.start()] + new + text[match.end():]


def load_metadata():
    """Load structural translations independently of the translation code."""
    directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), "translations")
    result = {}
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".metadata.json"):
            continue
        path = os.path.join(directory, name)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        code = name[:-len(".metadata.json")]
        if (not isinstance(data, dict) or data.get("version") != 1
                or data.get("language") != code or data.get("source") != "ru"
                or not isinstance(data.get("replacements"), list)):
            raise ValueError("invalid language metadata: " + path)
        pairs = []
        for item in data["replacements"]:
            if (not isinstance(item, dict) or not isinstance(item.get("source"), str)
                    or not item["source"] or not isinstance(item.get("target"), str)):
                raise ValueError("invalid language metadata replacement: " + path)
            pairs.append((item["source"], item["target"]))
        if len({old for old, _ in pairs}) != len(pairs):
            raise ValueError("duplicate language metadata replacement: " + path)
        result[code] = pairs
    return result


REPLACEMENTS = load_metadata()


def localize_structure(text, lang):
    for old, new in REPLACEMENTS[lang]:
        text = sub_once(text, old, new)
    text = replace_navigation(text, load_registry(), lang)
    if lang == "en":
        # The English page lives at the site root, unlike the source in ru/.
        text = text.replace('../assets/', 'assets/')
    return text


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def write_text_atomic(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def source_path(root):
    return os.path.join(root, "ru", "index.html")


def target_path(root, lang):
    registry = load_registry()
    directory = next((item["dir"] for item in registry["languages"] if item["code"] == lang), None)
    if directory is None:
        raise ValueError("language not in registry: " + lang)
    return os.path.join(root, directory, "index.html")


def source_hashes(source):
    return {
        m.group("id"): hash_of(m.group("body"))
        for m in SEGMENT.finditer(source)
    }


def translation_path(root, lang):
    if lang not in REPLACEMENTS:
        raise ValueError("unsupported language: " + lang)
    return os.path.join(root, "translations", lang + ".json")


def segments(text):
    matches = list(SEGMENT.finditer(text))
    result = {m.group("id"): {"hash": m.group("hash"), "body": m.group("body")}
              for m in matches}
    if not matches or len(result) != len(matches):
        raise ValueError("missing or duplicate TXT segments")
    return result


def save_translations(root, lang, entries):
    path = translation_path(root, lang)
    data = {"version": 1, "source": "ru", "language": lang, "segments": entries}
    write_text_atomic(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return path


def load_translations(root, lang):
    path = translation_path(root, lang)
    data = json.loads(read_text(path))
    if (not isinstance(data, dict) or data.get("version") != 1
            or data.get("source") != "ru" or data.get("language") != lang
            or not isinstance(data.get("segments"), dict)):
        raise ValueError("invalid translation file: " + path)
    for key, entry in data["segments"].items():
        if (not isinstance(entry, dict) or not isinstance(entry.get("body"), str)
                or not isinstance(entry.get("hash"), str)):
            raise ValueError("invalid translation segment: " + key)
    return data["segments"]


def import_translations(root, lang):
    path = translation_path(root, lang)
    if os.path.exists(path):
        raise FileExistsError("translation file already exists: " + path)
    source = read_text(source_path(root))
    src_segments = segments(source)
    entries = segments(read_text(target_path(root, lang)))
    hashes = source_hashes(source)
    if (src_segments.keys() != entries.keys()
            or any(entries[key]["hash"] != hashes[key] for key in hashes)):
        raise ValueError("page segments or hashes do not match the Russian source")
    return save_translations(root, lang, entries)


def render_page(source, lang, entries):
    source_entries = segments(source)
    hashes = source_hashes(source)
    if source_entries.keys() != entries.keys():
        raise ValueError("translation IDs do not match the Russian source")
    stale = [key for key in hashes if entries[key]["hash"] != hashes[key]]
    if stale:
        raise ValueError("translation hashes are out of date: " + ", ".join(stale))

    def replace(match):
        key = match.group("id")
        return begin_marker(key, hashes[key]) + entries[key]["body"] + end_marker(key)

    return localize_structure(SEGMENT.sub(replace, source), lang)


def build_page(root, lang, check=False):
    result = render_page(read_text(source_path(root)), lang, load_translations(root, lang))
    path = target_path(root, lang)
    if check:
        if not os.path.exists(path) or read_text(path) != result:
            raise ValueError("generated page differs from existing page: " + path)
    else:
        write_text_atomic(path, result)
    return path


def rewrite_markers(text, hashes, drop_stale=False):
    """Replace BEGIN markers with hashed ones; optionally drop IDs absent from hashes."""
    out = []
    cursor = 0
    kept = 0
    for m in SEGMENT.finditer(text):
        seg_id = m.group("id")
        out.append(text[cursor:m.start()])
        if seg_id in hashes:
            out.append(begin_marker(seg_id, hashes[seg_id]))
            out.append(m.group("body"))
            out.append(end_marker(seg_id))
            kept += 1
        elif not drop_stale:
            out.append(m.group(0))
        cursor = m.end()
    out.append(text[cursor:])
    return "".join(out), kept


def update_shared_files(root):
    # Shared navigation is generated separately by sync_languages.py.
    return None


def seed_source(root):
    path = source_path(root)
    source = read_text(path)
    hashes = source_hashes(source)
    if not hashes:
        raise RuntimeError("no TXT segments found in the source")
    new_text, kept = rewrite_markers(source, hashes)
    if new_text != source:
        write_text(path, new_text)
    log("[ru] seeded %d segment hashes -> %s" % (kept, path))
    return path


def sync_hashes(root, lang):
    if os.path.exists(translation_path(root, lang)):
        raise RuntimeError("sync-hashes is unavailable when a translation file exists; "
                           "use --changed-only to translate changed segments")
    source = read_text(source_path(root))
    hashes = source_hashes(source)
    path = target_path(root, lang)
    if not os.path.exists(path):
        raise RuntimeError("target page does not exist: " + path)
    target = read_text(path)
    new_text, kept = rewrite_markers(target, hashes, drop_stale=True)
    stale = len(SEGMENT.findall(target)) - len(SEGMENT.findall(new_text))
    if new_text != target:
        write_text(path, new_text)
    log("[%s] synced %d hashes, removed %d stale IDs -> %s"
        % (lang, kept, stale, path))
    return path


def progress_path(root, src, lang):
    """Keep unfinished translations outside the published site."""
    key = hashlib.sha256(os.path.abspath(root).encode("utf-8")).hexdigest()[:16]
    return os.path.join(tempfile.gettempdir(), "website-translation-" + key,
                        "%s-%s.json" % (src, lang))


def save_progress(path, progress):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # Atomic replacement keeps the previous checkpoint if writing is interrupted.
    fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(progress, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def translate_page(root, src, lang, pause, changed_only):
    source = read_text(source_path(root))
    matches = list(SEGMENT.finditer(source))
    total = len(matches)
    if total == 0:
        raise RuntimeError("no TXT segments found in the source")
    hashes = {m.group("id"): hash_of(m.group("body")) for m in matches}
    if len(hashes) != total:
        raise RuntimeError("duplicate TXT segment IDs in the source")

    # Validate all structural replacements before spending time on requests.
    localize_structure(source, lang)

    path = target_path(root, lang)
    data_path = translation_path(root, lang)
    if os.path.exists(data_path):
        existing = load_translations(root, lang)
    else:
        existing_text = read_text(path) if os.path.exists(path) else ""
        existing = segments(existing_text) if SEGMENT.search(existing_text) else {}
    checkpoint = progress_path(root, src, lang)
    progress = {}
    if os.path.exists(checkpoint):
        with open(checkpoint, encoding="utf-8") as f:
            progress = json.load(f)
        if not isinstance(progress, dict):
            raise ValueError("invalid translation checkpoint: " + checkpoint)
        log("[%s] resuming saved progress from %s" % (lang, checkpoint))

    def source_key(match):
        return hashlib.sha256(match.group("body").encode("utf-8")).hexdigest()

    def cached(match):
        item = progress.get(match.group("id"))
        return (isinstance(item, dict) and item.get("source") == source_key(match)
                and isinstance(item.get("body"), str))

    def needs_translation(seg_id):
        if not changed_only:
            return True
        prev = existing.get(seg_id)
        return prev is None or prev.get("hash") != hashes[seg_id]

    pending = {m.group("id") for m in matches
               if needs_translation(m.group("id")) and not cached(m)}
    log("[%s] %d segments, %d requests, ~%.0f min of pauses alone"
        % (lang, total, len(pending), len(pending) * pause / 60))

    translator = Translator(
        urllib.request.build_opener(), src, lang, pause, len(pending)
    )
    pieces = []
    entries = {}
    cursor = 0
    for m in matches:
        seg_id = m.group("id")
        pieces.append(source[cursor:m.start()])
        if seg_id in pending:
            new_body = translator.run(m.group("body"))
            progress[seg_id] = {"source": source_key(m), "body": new_body}
            save_progress(checkpoint, progress)
        elif cached(m) and needs_translation(seg_id):
            new_body = progress[seg_id]["body"]
        else:
            new_body = existing[seg_id]["body"]
        entries[seg_id] = {"hash": hashes[seg_id], "body": new_body}
        pieces.append(begin_marker(seg_id, hashes[seg_id]))
        pieces.append(new_body)
        pieces.append(end_marker(seg_id))
        cursor = m.end()
    pieces.append(source[cursor:])

    result = localize_structure("".join(pieces), lang)
    save_translations(root, lang, entries)
    write_text_atomic(path, result)
    update_shared_files(root)
    if os.path.exists(checkpoint):
        os.remove(checkpoint)
    log("[%s] done, %d requests -> %s" % (lang, translator.sent, path))
    return path


def main():
    ap = argparse.ArgumentParser(
        description="Translate marked HTML one segment per request, with change hashes"
    )
    ap.add_argument("--root", default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--src", default="ru")
    ap.add_argument("--lang", default="es")
    ap.add_argument("--pause", type=float, default=5.0)
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument("--import-page", action="store_true",
                       help="import existing marked page into translations/<lang>.json")
    modes.add_argument("--build", action="store_true",
                       help="build page from saved translations without network requests")
    modes.add_argument("--check-build", action="store_true",
                       help="check whether saved translations reproduce the current page")
    modes.add_argument("--seed-source", action="store_true",
                     help="put hashes into ru/index.html without requests")
    modes.add_argument("--sync-hashes", action="store_true",
                    help="copy ru hashes into the target page without requests")
    ap.add_argument("--changed-only", action="store_true",
                    help="retranslate only segments whose hash differs")
    args = ap.parse_args()

    if args.import_page:
        print(import_translations(args.root, args.lang))
    elif args.build or args.check_build:
        print(build_page(args.root, args.lang, check=args.check_build))
    elif args.seed_source:
        print(seed_source(args.root))
    elif args.sync_hashes:
        print(sync_hashes(args.root, args.lang))
    else:
        print(translate_page(args.root, args.src, args.lang, args.pause,
                             args.changed_only))


if __name__ == "__main__":
    main()
