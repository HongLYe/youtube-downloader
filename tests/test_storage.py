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


def test_wrong_shape_settings_are_preserved(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('[1, 2]', encoding="utf-8")
    store = JsonStore(str(path), str(tmp_path / "history.json"))
    assert store.load_settings({"theme": "system"}) == {"theme": "system"}
    assert not store.save_settings({"theme": "dark"})
    assert path.read_text(encoding="utf-8") == '[1, 2]'


def test_wrong_shape_history_or_entry_is_preserved(tmp_path):
    path = tmp_path / "history.json"
    for value in ('{"title": "track"}', '[{"title": "ok"}, 5]'):
        path.write_text(value, encoding="utf-8")
        store = JsonStore(str(tmp_path / "settings.json"), str(path))
        assert store.load_history() == []
        assert not store.save_history([])
        assert path.read_text(encoding="utf-8") == value


def test_history_accepts_legacy_dict_entries(tmp_path):
    path = tmp_path / "history.json"
    path.write_text('[{"title": "old"}]', encoding="utf-8")
    store = JsonStore(str(tmp_path / "settings.json"), str(path))
    assert store.load_history() == [{"title": "old"}]
    assert store.save_history([{"title": "new"}])


def test_invalid_known_settings_and_history_fields_are_preserved(tmp_path):
    settings = tmp_path / 'settings.json'
    history = tmp_path / 'history.json'
    settings.write_text('{"download_folder": ["bad"]}')
    history.write_text('[{"title": ["bad"]}]')
    store = JsonStore(str(settings), str(history))
    assert store.load_settings({"download_folder": "default"}) == {"download_folder": "default"}
    assert store.load_history() == []
    assert not store.save_settings({})
    assert not store.save_history([])
    assert settings.read_text() == '{"download_folder": ["bad"]}'
    assert history.read_text() == '[{"title": ["bad"]}]'
