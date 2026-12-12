import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from translate_metadata import build_metadata


class MetadataTest(unittest.TestCase):
    def test_metadata_preserves_structure_and_escapes(self):
        data = build_metadata("zh-CN", lambda text: 'Translated "text" & more',
                              "https://maximofcom.github.io/Website/")
        replacements = {item["source"]: item["target"] for item in data["replacements"]}
        self.assertIn('lang="zh-CN"', replacements['<html lang="ru" data-theme="light">'])
        self.assertIn("Website/zh-CN/", next(value for key, value in replacements.items()
                                             if 'property="og:url"' in key))
        self.assertIn("&quot;", next(value for key, value in replacements.items()
                                       if key.startswith("<title>")))
        script = next(value for key, value in replacements.items() if key.startswith("<script>"))
        self.assertIn('"lang":"zh-CN"', script)
        self.assertIn(r'\"text\"', script)


if __name__ == "__main__":
    unittest.main()
