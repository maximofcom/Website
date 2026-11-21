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
import time
import urllib.parse
import urllib.request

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


def translate_one(opener, text, src, dst):
    """One request for one segment. Returns the translated string."""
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


HREFLANG_RU = """  <link rel="canonical" href="https://maximofcom.github.io/Website/ru/">
  <link rel="alternate" hreflang="en" href="https://maximofcom.github.io/Website/">
    <link rel="alternate" hreflang="ru" href="https://maximofcom.github.io/Website/ru/">
    <link rel="alternate" hreflang="es" href="https://maximofcom.github.io/Website/es/">
    <link rel="alternate" hreflang="x-default" href="https://maximofcom.github.io/Website/">
"""

HREFLANG_EN = """  <link rel="canonical" href="https://maximofcom.github.io/Website/">
  <link rel="alternate" hreflang="en" href="https://maximofcom.github.io/Website/">
    <link rel="alternate" hreflang="ru" href="https://maximofcom.github.io/Website/ru/">
    <link rel="alternate" hreflang="es" href="https://maximofcom.github.io/Website/es/">
    <link rel="alternate" hreflang="x-default" href="https://maximofcom.github.io/Website/">
"""

HREFLANG_ES = """  <link rel="canonical" href="https://maximofcom.github.io/Website/es/">
  <link rel="alternate" hreflang="en" href="https://maximofcom.github.io/Website/">
    <link rel="alternate" hreflang="ru" href="https://maximofcom.github.io/Website/ru/">
    <link rel="alternate" hreflang="es" href="https://maximofcom.github.io/Website/es/">
    <link rel="alternate" hreflang="x-default" href="https://maximofcom.github.io/Website/">
"""

OPTIONS_RU = ('<option value="en">&#127468;&#127463; English</option>'
              '<option value="ru" selected>&#127479;&#127482; Русский</option>')
OPTIONS_EN = ('<option value="en" selected>&#127468;&#127463; English</option>'
              '<option value="ru">&#127479;&#127482; Русский</option>'
              '<option value="es">&#127466;&#127480; Español</option>')
OPTIONS_ES = ('<option value="en">&#127468;&#127463; English</option>'
              '<option value="ru">&#127479;&#127482; Русский</option>'
              '<option value="es" selected>&#127466;&#127480; Español</option>')

# Structural strings are manual, one per language; the translator never sees them.
REPLACEMENTS_ES = [
    ('<html lang="ru" data-theme="light">',
     '<html lang="es" data-theme="light">'),
    ('<title>Как стать носителем иностранных языков за 4 месяца — Maximov Alexander</title>',
     '<title>Cómo convertirte en hablante nativo de idiomas extranjeros en 4 meses — Maximov Alexander</title>'),
    ('<meta name="description" content="Книга Maximov Alexander: быстрый метод изучения иностранных языков. Все главы на одной странице.">',
     '<meta name="description" content="El libro de Maximov Alexander: un método rápido para aprender idiomas extranjeros. Todos los capítulos en una sola página.">'),
    (HREFLANG_RU, HREFLANG_ES),
    ('<meta property="og:title" content="Как стать носителем иностранных языков за 4 месяца">',
     '<meta property="og:title" content="Cómo convertirte en hablante nativo de idiomas extranjeros en 4 meses">'),
    ('<meta property="og:description" content="Быстрый метод изучения иностранных языков: сначала понимание на слух, без зубрёжки грамматики. Полная книга онлайн.">',
     '<meta property="og:description" content="Un método rápido para aprender idiomas extranjeros: primero comprensión auditiva, sin memorizar gramática. El libro completo en línea.">'),
    ('<meta property="og:url" content="https://maximofcom.github.io/Website/ru/">',
     '<meta property="og:url" content="https://maximofcom.github.io/Website/es/">'),
    ('<meta property="og:image" content="https://maximofcom.github.io/Website/assets/img/og-ru.png">',
     '<meta property="og:image" content="https://maximofcom.github.io/Website/assets/img/og-en.png">'),
    ('<meta property="og:image:alt" content="Обложка книги: Как стать носителем иностранных языков за 4 месяца">',
     '<meta property="og:image:alt" content="Portada del libro: Cómo convertirte en hablante nativo de idiomas extranjeros en 4 meses">'),
    ('<meta property="og:locale" content="ru_RU">',
     '<meta property="og:locale" content="es_ES">'),
    ('<meta name="twitter:title" content="Как стать носителем иностранных языков за 4 месяца">',
     '<meta name="twitter:title" content="Cómo convertirte en hablante nativo de idiomas extranjeros en 4 meses">'),
    ('<meta name="twitter:description" content="Быстрый метод изучения иностранных языков: сначала понимание на слух, без зубрёжки грамматики. Полная книга онлайн.">',
     '<meta name="twitter:description" content="Un método rápido para aprender idiomas extranjeros: primero comprensión auditiva, sin memorizar gramática. El libro completo en línea.">'),
    ('<meta name="twitter:image" content="https://maximofcom.github.io/Website/assets/img/og-ru.png">',
     '<meta name="twitter:image" content="https://maximofcom.github.io/Website/assets/img/og-en.png">'),
    ('"name":"Как стать носителем иностранных языков за 4 месяца"',
     '"name":"Cómo convertirte en hablante nativo de idiomas extranjeros en 4 meses"'),
    ('"inLanguage":"ru"', '"inLanguage":"es"'),
    ('"url":"https://maximofcom.github.io/Website/ru/"',
     '"url":"https://maximofcom.github.io/Website/es/"'),
    ('"description":"Быстрый метод изучения иностранных языков: сначала понимание на слух, без зубрёжки грамматики. Полная книга онлайн."',
     '"description":"Un método rápido para aprender idiomas extranjeros: primero comprensión auditiva, sin memorizar gramática. El libro completo en línea."'),
    ('"image":"https://maximofcom.github.io/Website/assets/img/og-ru.png"',
     '"image":"https://maximofcom.github.io/Website/assets/img/og-en.png"'),
    ('aria-label="Разделы сайта"', 'aria-label="Secciones del sitio"'),
    ('aria-label="Переключить светлую и тёмную тему"',
     'aria-label="Cambiar entre tema claro y oscuro"'),
    ('<label class="visually-hidden" for="lang-select">Язык сайта</label>',
     '<label class="visually-hidden" for="lang-select">Idioma del sitio</label>'),
    ('<label class="visually-hidden" for="lang-select-footer">Язык сайта</label>',
     '<label class="visually-hidden" for="lang-select-footer">Idioma del sitio</label>'),
    ('<span>HTML, CSS и JavaScript без внешних библиотек</span>',
     '<span>HTML, CSS y JavaScript sin bibliotecas externas</span>'),
    ('<script>window.SITE_UI = {"lang":"ru","loadError":"Не удалось загрузить текст книги: проверьте файл данных.","themeToDark":"Включить тёмную тему","themeToLight":"Включить светлую тему"};</script>',
     '<script>window.SITE_UI = {"lang":"es","loadError":"No se pudo cargar el texto del libro.","themeToDark":"Activar el tema oscuro","themeToLight":"Activar el tema claro"};</script>'),
]

REPLACEMENTS_EN = [
    ('<html lang="ru" data-theme="light">',
     '<html lang="en" data-theme="light">'),
    ('<title>Как стать носителем иностранных языков за 4 месяца — Maximov Alexander</title>',
     '<title>How to become a native speaker of foreign languages in 4 months — Maximov Alexander</title>'),
    ('<meta name="description" content="Книга Maximov Alexander: быстрый метод изучения иностранных языков. Все главы на одной странице.">',
     '<meta name="description" content="Maximov Alexander&#39;s book: a fast method for learning foreign languages. Read all chapters on one page.">'),
    (HREFLANG_RU, HREFLANG_EN),
    ('<meta property="og:title" content="Как стать носителем иностранных языков за 4 месяца">',
     '<meta property="og:title" content="How to become a native speaker of foreign languages in 4 months">'),
    ('<meta property="og:description" content="Быстрый метод изучения иностранных языков: сначала понимание на слух, без зубрёжки грамматики. Полная книга онлайн.">',
     '<meta property="og:description" content="A fast method for learning foreign languages: listening comprehension first, no grammar drills. Read the complete book online.">'),
    ('<meta property="og:url" content="https://maximofcom.github.io/Website/ru/">',
     '<meta property="og:url" content="https://maximofcom.github.io/Website/">'),
    ('<meta property="og:image" content="https://maximofcom.github.io/Website/assets/img/og-ru.png">',
     '<meta property="og:image" content="https://maximofcom.github.io/Website/assets/img/og-en.png">'),
    ('<meta property="og:image:alt" content="Обложка книги: Как стать носителем иностранных языков за 4 месяца">',
     '<meta property="og:image:alt" content="Book cover: How to become a native speaker of foreign languages in 4 months">'),
    ('<meta property="og:locale" content="ru_RU">',
     '<meta property="og:locale" content="en_EN">'),
    ('<meta name="twitter:title" content="Как стать носителем иностранных языков за 4 месяца">',
     '<meta name="twitter:title" content="How to become a native speaker of foreign languages in 4 months">'),
    ('<meta name="twitter:description" content="Быстрый метод изучения иностранных языков: сначала понимание на слух, без зубрёжки грамматики. Полная книга онлайн.">',
     '<meta name="twitter:description" content="A fast method for learning foreign languages: listening comprehension first, no grammar drills. Read the complete book online.">'),
    ('<meta name="twitter:image" content="https://maximofcom.github.io/Website/assets/img/og-ru.png">',
     '<meta name="twitter:image" content="https://maximofcom.github.io/Website/assets/img/og-en.png">'),
    ('"name":"Как стать носителем иностранных языков за 4 месяца"',
     '"name":"How to become a native speaker of foreign languages in 4 months"'),
    ('"inLanguage":"ru"', '"inLanguage":"en"'),
    ('"url":"https://maximofcom.github.io/Website/ru/"',
     '"url":"https://maximofcom.github.io/Website/"'),
    ('"description":"Быстрый метод изучения иностранных языков: сначала понимание на слух, без зубрёжки грамматики. Полная книга онлайн."',
     '"description":"A fast method for learning foreign languages: listening comprehension first, no grammar drills. Read the complete book online."'),
    ('"image":"https://maximofcom.github.io/Website/assets/img/og-ru.png"',
     '"image":"https://maximofcom.github.io/Website/assets/img/og-en.png"'),
    ('aria-label="Разделы сайта"', 'aria-label="Site sections"'),
    ('aria-label="Переключить светлую и тёмную тему"',
     'aria-label="Toggle light and dark theme"'),
    ('<label class="visually-hidden" for="lang-select">Язык сайта</label>',
     '<label class="visually-hidden" for="lang-select">Site language</label>'),
    ('<label class="visually-hidden" for="lang-select-footer">Язык сайта</label>',
     '<label class="visually-hidden" for="lang-select-footer">Site language</label>'),
    ('<span>HTML, CSS и JavaScript без внешних библиотек</span>',
     '<span>HTML, CSS and vanilla JavaScript</span>'),
    ('<script>window.SITE_UI = {"lang":"ru","loadError":"Не удалось загрузить текст книги: проверьте файл данных.","themeToDark":"Включить тёмную тему","themeToLight":"Включить светлую тему"};</script>',
     '<script>window.SITE_UI = {"lang":"en","loadError":"The book text could not be loaded. Check the data file.","themeToDark":"Switch to dark theme","themeToLight":"Switch to light theme"};</script>'),
]

REPLACEMENTS = {"en": REPLACEMENTS_EN, "es": REPLACEMENTS_ES}
OPTIONS = {"en": OPTIONS_EN, "es": OPTIONS_ES}

def localize_structure(text, lang):
    for old, new in REPLACEMENTS[lang]:
        text = sub_once(text, old, new)
    if text.count(OPTIONS_RU) != 2:
        raise RuntimeError("expected two language selects in the source")
    return text.replace(OPTIONS_RU, OPTIONS[lang])


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def source_path(root):
    return os.path.join(root, "ru", "index.html")


def target_path(root, lang):
    return os.path.join(root, lang, "index.html")


def source_hashes(source):
    return {
        m.group("id"): hash_of(m.group("body"))
        for m in SEGMENT.finditer(source)
    }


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
    langs_path = os.path.join(root, "assets", "js", "langs.js")
    langs = read_text(langs_path)
    old = '    { code: "ru", name: "🇷🇺 Русский", dir: "ru/" }'
    new = old + ',\n    { code: "es", name: "🇪🇸 Español", dir: "es/" }'
    if 'code: "es"' not in langs:
        write_text(langs_path, sub_once(langs, old, new))

    insertion = ('    <link rel="alternate" hreflang="ru" '
                 'href="https://maximofcom.github.io/Website/ru/">\n')
    es_link = ('    <link rel="alternate" hreflang="es" '
               'href="https://maximofcom.github.io/Website/es/">\n')
    for rel in ("index.html", os.path.join("ru", "index.html")):
        path = os.path.join(root, rel)
        page = read_text(path)
        if 'hreflang="es"' in page:
            continue
        write_text(path, sub_once(page, insertion, insertion + es_link))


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


def translate_page(root, src, lang, pause, changed_only):
    source = read_text(source_path(root))
    matches = list(SEGMENT.finditer(source))
    total = len(matches)
    if total == 0:
        raise RuntimeError("no TXT segments found in the source")
    hashes = {m.group("id"): hash_of(m.group("body")) for m in matches}

    # Validate all structural replacements before spending time on requests.
    localize_structure(source, lang)

    path = target_path(root, lang)
    existing_text = read_text(path) if os.path.exists(path) else ""
    existing = {m.group("id"): m for m in SEGMENT.finditer(existing_text)}

    def needs_translation(seg_id):
        if not changed_only:
            return True
        prev = existing.get(seg_id)
        return prev is None or prev.group("hash") != hashes[seg_id]

    pending = {m.group("id") for m in matches if needs_translation(m.group("id"))}
    log("[%s] %d segments, %d requests, ~%.0f min of pauses alone"
        % (lang, total, len(pending), len(pending) * pause / 60))

    translator = Translator(
        urllib.request.build_opener(), src, lang, pause, len(pending)
    )
    pieces = []
    cursor = 0
    for m in matches:
        seg_id = m.group("id")
        pieces.append(source[cursor:m.start()])
        if seg_id in pending:
            new_body = translator.run(m.group("body"))
        else:
            new_body = existing[seg_id].group("body")
        pieces.append(begin_marker(seg_id, hashes[seg_id]))
        pieces.append(new_body)
        pieces.append(end_marker(seg_id))
        cursor = m.end()
    pieces.append(source[cursor:])

    result = localize_structure("".join(pieces), lang)
    write_text(path, result)
    update_shared_files(root)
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
    ap.add_argument("--seed-source", action="store_true",
                    help="put hashes into ru/index.html without requests")
    ap.add_argument("--sync-hashes", action="store_true",
                    help="copy ru hashes into the target page without requests")
    ap.add_argument("--changed-only", action="store_true",
                    help="retranslate only segments whose hash differs")
    args = ap.parse_args()

    if args.seed_source:
        print(seed_source(args.root))
    elif args.sync_hashes:
        print(sync_hashes(args.root, args.lang))
    else:
        print(translate_page(args.root, args.src, args.lang, args.pause,
                             args.changed_only))


if __name__ == "__main__":
    main()
