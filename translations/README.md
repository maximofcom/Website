# Translations and static pages

`ru/index.html` is the source of the layout and the only source language.
Only fragments between `TXT` markers are sent for translation. Keep their IDs
stable. `en.json` and `es.json` contain the translated HTML fragments and the
hashes of their Russian source text; edit these files, not generated pages, to
correct translations. Do not change a hash to claim an outdated translation is
current.

`en.metadata.json` and `es.metadata.json` contain language-specific structural
strings that are outside the marked fragments, such as page metadata and
interface labels. Each replacement has an exact Russian `source` and localized
`target`. When editing these strings in the Russian HTML, update the matching
source in each metadata file as well. Generation fails if a required source
string is missing rather than silently publishing incorrect metadata.

Generate the static pages without network requests:

```sh
python translate_html_1p.py --lang en --build
python translate_html_1p.py --lang es --build
```

English is generated at `index.html`, Spanish at `es/index.html`. When the
Russian source changes, update its marker hashes and translate changed segments:

```sh
python translate_html_1p.py --seed-source
python translate_html_1p.py --lang en --changed-only
python translate_html_1p.py --lang es --changed-only
```

The translator saves unfinished work outside the site and resumes it on the
next run. Once successful, it updates the translation JSON and the static page.
`--build` refuses missing or outdated fragments, so it never labels an old
translation as current.

Check the generated pages and run the tests:

```sh
python tests/check_site.py
python -m unittest discover -s tests -p "test_*.py"
```

To import an existing marked page for a language, use `--import-page`. It
refuses to overwrite an existing translation file and requires matching source
IDs and hashes. `languages.json` is the source for language names, paths and
URLs. Run `python sync_languages.py` to regenerate selectors, `hreflang`,
canonical links, JavaScript navigation and the sitemap. The command validates
all translations before writing the pages.

Adding a new language still requires a metadata file with its structural
metadata and interface strings, and a complete current translation JSON.
Do not add an unfinished language to the published registry: synchronization
will refuse to run until its translation is ready.
