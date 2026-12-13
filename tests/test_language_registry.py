import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language_registry import (load_registry, options, pending_codes,
                               seo_links, urls)


class LanguageRegistryTest(unittest.TestCase):
    def test_current_urls_and_selected_option(self):
        registry = load_registry()
        self.assertEqual(urls(registry)["en"], registry["base_url"])
        self.assertEqual(urls(registry)["ru"], registry["base_url"] + "ru/")
        self.assertIn('value="es" selected', options(registry, "es"))
        self.assertIn('hreflang="x-default"', seo_links(registry, "en"))

    def test_duplicate_paths_are_rejected(self):
        registry = load_registry()
        registry["languages"][2]["dir"] = registry["languages"][1]["dir"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "languages.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_registry(path)

    def test_region_and_script_codes(self):
        registry = load_registry()
        registry["languages"] = [item for item in registry["languages"]
                                 if item["code"] not in ("zh-CN", "zh-TW", "pa-Arab")]
        for code in ("zh-CN", "zh-TW", "pa-Arab"):
            registry["languages"].append({"code": code, "name": code, "dir": code + "/"})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "languages.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            loaded = load_registry(path)
        self.assertIn('hreflang="zh-CN"', seo_links(loaded, "en"))

    def test_pending_codes_skip_known_and_unsupported(self):
        registry = load_registry()
        # Use a code absent from the registry: real codes become known once translated.
        lines = ["en\tEnglish", "pcm\tNigerian", "xx\tTest"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "languages.txt"
            path.write_text("\n".join(lines), encoding="utf-8")
            self.assertEqual(pending_codes(registry, path), ["xx"])


if __name__ == "__main__":
    unittest.main()
