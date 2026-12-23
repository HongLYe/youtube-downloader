import contextlib
import io
import sys
import unittest
from types import ModuleType
from unittest.mock import patch

import main


class MainTests(unittest.TestCase):
    def test_missing_ffmpeg_exits_before_importing_gtk(self):
        stderr = io.StringIO()
        with patch("main.shutil.which", return_value=None), patch.dict(sys.modules, {"native_ui.app": None}), contextlib.redirect_stderr(stderr):
            self.assertEqual(main.main(), 1)
        self.assertIn("FFmpeg is required", stderr.getvalue())

    def test_gtk_import_error_is_reported_cleanly(self):
        stderr = io.StringIO()
        with patch("main.shutil.which", return_value="/usr/bin/ffmpeg"), patch.dict(
            sys.modules, {"native_ui.app": None}
        ), contextlib.redirect_stderr(stderr):
            self.assertEqual(main.main(), 1)
        self.assertIn("Could not start the app", stderr.getvalue())
        self.assertIn("Install GTK 4", stderr.getvalue())

    def test_app_receives_command_line_arguments_and_returns_status(self):
        module = ModuleType("native_ui.app")
        expected_args = ["main.py", "--help"]
        app = type("App", (), {"run": lambda self, args: 7})()
        module.DownloaderApp = lambda: app
        with patch("main.shutil.which", return_value="/usr/bin/ffmpeg"), patch.dict(sys.modules, {"native_ui.app": module}), patch.object(sys, "argv", expected_args):
            self.assertEqual(main.main(), 7)


if __name__ == "__main__":
    unittest.main()
