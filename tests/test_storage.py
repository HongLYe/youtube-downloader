import json
import tempfile
import unittest
from pathlib import Path

from core.storage import JsonStore


class JsonStoreTests(unittest.TestCase):
    def test_corrupt_file_is_preserved_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "settings.json"
            history = Path(directory) / "history.json"
            settings.write_text('{broken', encoding="utf-8")
            store = JsonStore(str(settings), str(history))

            self.assertEqual(store.load_settings({"theme": "system"}), {"theme": "system"})
            self.assertFalse(store.save_settings({"theme": "dark"}))
            self.assertEqual(settings.read_text(encoding="utf-8"), '{broken')

    def test_writes_are_valid_json_and_create_parent_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "config" / "settings.json"
            store = JsonStore(str(settings), str(Path(directory) / "history.json"))

            self.assertTrue(store.save_settings({"theme": "dark"}))
            self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), {"theme": "dark"})


if __name__ == "__main__":
    unittest.main()
