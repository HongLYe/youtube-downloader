"""Regression tests for paths opened from the native UI."""
import ast
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock


def load_open_path(opener):
    # Exercise the real UI method without needing GTK or a display in CI.
    source = Path("native_ui/app.py").read_text(encoding="utf-8")
    app = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == "DownloaderApp")
    method = next(node for node in app.body if isinstance(node, ast.FunctionDef) and node.name == "open_path")
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    namespace = {"os": os, "open_file": opener}
    exec(compile(module, "native_ui/app.py", "exec"), namespace)
    return namespace["open_path"]


class HistoryPathSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "songs"
        self.root.mkdir()
        self.file = self.root / "album" / "song.mp3"
        self.file.parent.mkdir()
        self.file.touch()
        self.outside = Path(self.temp.name) / "secret.mp3"
        self.outside.touch()
        self.opener = Mock(return_value={"success": True})
        self.open_path = load_open_path(self.opener)
        self.app = Mock()
        self.app.downloader.song_dir = str(self.root)

    def test_play_and_show_open_resolved_files_in_current_folder(self):
        for reveal in (False, True):
            with self.subTest(reveal=reveal):
                self.open_path(self.app, str(self.file), reveal)
                self.opener.assert_called_once_with(str(self.file.resolve()), reveal=reveal)
                self.opener.reset_mock()

    def test_open_folder_still_works(self):
        self.open_path(self.app, str(self.root))
        self.opener.assert_called_once_with(str(self.root.resolve()), reveal=False)

    def test_outside_traversal_and_sibling_paths_are_blocked_for_both_actions(self):
        sibling = self.root.parent / "songs-other"
        sibling.mkdir()
        sibling_file = sibling / "song.mp3"
        sibling_file.touch()
        for path in (self.outside, self.root / ".." / self.outside.name, sibling_file):
            for reveal in (False, True):
                with self.subTest(path=path, reveal=reveal):
                    self.open_path(self.app, str(path), reveal)
                    self.opener.assert_not_called()
                    self.app.status.set_label.assert_called()

    def test_symlink_escape_is_blocked(self):
        link = self.root / "link.mp3"
        try:
            link.symlink_to(self.outside)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.open_path(self.app, str(link))
        self.opener.assert_not_called()

    def test_symlink_inside_folder_opens_resolved_target(self):
        link = self.root / "link.mp3"
        try:
            link.symlink_to(self.file)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.open_path(self.app, str(link), True)
        self.opener.assert_called_once_with(str(self.file.resolve()), reveal=True)

    def test_open_failure_is_reported(self):
        self.opener.return_value = {"success": False, "error": "opener failed"}
        self.open_path(self.app, str(self.file))
        self.app.status.set_label.assert_called_once_with("Could not open: opener failed")

    def test_missing_and_invalid_paths_are_blocked(self):
        for path in (str(self.root / "missing"), "", None, "bad\0path"):
            with self.subTest(path=path):
                self.open_path(self.app, path)
                self.opener.assert_not_called()

    def test_previous_folder_is_blocked_after_settings_change(self):
        new_root = self.root.parent / "new-songs"
        new_root.mkdir()
        self.app.downloader.song_dir = str(new_root)
        self.open_path(self.app, str(self.file))
        self.opener.assert_not_called()


if __name__ == "__main__":
    unittest.main()
