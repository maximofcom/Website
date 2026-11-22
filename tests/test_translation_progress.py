#!/usr/bin/env python3
"""Exercise interrupted translations without sending network requests."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import translate_html_1p as translator


def segment(name, text):
    return f"<!-- TXT:{name}:BEGIN --><p>{text}</p><!-- TXT:{name}:END -->"


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "ru").mkdir()
        self.source = self.root / "ru" / "index.html"
        self.source.write_text(segment("one", "Первый") + segment("two", "Второй"),
                               encoding="utf-8")
        self.target = self.root / "index.html"
        self.target.write_text("old page", encoding="utf-8")
        self.checkpoint = self.root / "progress.json"

    def run_translation(self, translate):
        with (patch.object(translator, "localize_structure", side_effect=lambda text, lang: text),
              patch.object(translator, "update_shared_files"),
              patch.object(translator, "progress_path", return_value=str(self.checkpoint)),
              patch.object(translator.Translator, "run", side_effect=translate)):
            return translator.translate_page(str(self.root), "ru", "en", 0, False)

    def test_resume_after_failure_and_only_publish_on_success(self):
        calls = []

        def interrupted(body):
            calls.append(body)
            if len(calls) == 2:
                raise RuntimeError("connection lost")
            return "<p>First</p>"

        with self.assertRaisesRegex(RuntimeError, "connection lost"):
            self.run_translation(interrupted)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "old page")
        self.assertEqual(set(json.loads(self.checkpoint.read_text(encoding="utf-8"))), {"one"})
        resumed = []

        def finish(body):
            resumed.append(body)
            return "<p>Second</p>"

        self.run_translation(finish)
        self.assertEqual(resumed, ["<p>Второй</p>"])
        text = self.target.read_text(encoding="utf-8")
        self.assertIn("<p>First</p>", text)
        self.assertIn("<p>Second</p>", text)
        self.assertFalse(self.checkpoint.exists())
        source = translator.source_hashes(self.source.read_text(encoding="utf-8"))
        result = {m.group("id"): m.group("hash") for m in translator.SEGMENT.finditer(text)}
        self.assertEqual(source, result)

    def test_changed_source_invalidates_checkpoint(self):
        def interrupted(body):
            if "Второй" in body:
                raise RuntimeError("connection lost")
            return "<p>Old first</p>"

        with self.assertRaises(RuntimeError):
            self.run_translation(interrupted)
        self.source.write_text(segment("one", "Новый первый") + segment("two", "Второй"),
                               encoding="utf-8")
        calls = []

        def finish(body):
            calls.append(body)
            return "<p>New translation</p>"

        self.run_translation(finish)
        self.assertEqual(calls, ["<p>Новый первый</p>", "<p>Второй</p>"])
        self.assertNotIn("Old first", self.target.read_text(encoding="utf-8"))

    def test_english_structure_uses_root_asset_paths(self):
        source = (Path(__file__).resolve().parents[1] / "ru" / "index.html").read_text(encoding="utf-8")
        result = translator.localize_structure(source, "en")
        self.assertNotIn("../assets/", result)
        self.assertIn('href="assets/css/style.css"', result)
        self.assertIn('src="assets/js/langs.js"', result)

    def test_build_rejects_changed_source_without_modifying_page(self):
        with patch.object(translator, "localize_structure", side_effect=lambda text, lang: text):
            source = self.source.read_text(encoding="utf-8")
            entries = {
                m.group("id"): {"hash": translator.hash_of(m.group("body")),
                                "body": "<p>Translation</p>"}
                for m in translator.SEGMENT.finditer(source)
            }
            translator.save_translations(str(self.root), "en", entries)
            translator.build_page(str(self.root), "en")
            before = self.target.read_text(encoding="utf-8")
            self.source.write_text(segment("one", "Изменённый") + segment("two", "Второй"),
                                   encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "out of date"):
                translator.build_page(str(self.root), "en")
            self.assertEqual(before, self.target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
