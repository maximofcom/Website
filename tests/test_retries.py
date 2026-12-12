import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import translate_html_1p as translator


class RetryTest(unittest.TestCase):
    def test_empty_answer_is_retried(self):
        answers = iter(["", "  ", "Перевод"])
        with (patch.object(translator, "BACKOFF", (0.0, 0.0, 0.0)),
              patch.object(translator, "request_translation",
                           side_effect=lambda *a: next(answers))):
            self.assertEqual(translator.translate_one(None, "Текст", "ru", "fr"), "Перевод")

    def test_network_error_is_retried(self):
        def broken(*args):
            raise OSError("connection reset")
        with (patch.object(translator, "BACKOFF", (0.0,)),
              patch.object(translator, "request_translation", side_effect=broken)):
            with self.assertRaisesRegex(RuntimeError, "after retries"):
                translator.translate_one(None, "Текст", "ru", "fr")


if __name__ == "__main__":
    unittest.main()
