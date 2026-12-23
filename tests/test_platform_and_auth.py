import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from utils.auth import setup_authentication
from utils.platform import open_file


class PlatformAndAuthTests(unittest.TestCase):
    def test_open_file_uses_platform_specific_commands(self):
        with patch("utils.platform.sys.platform", "linux"), patch("utils.platform.subprocess.Popen") as popen:
            self.assertEqual(open_file("/tmp/song.mp3", reveal=True), {"success": True})
            popen.assert_called_once_with(["xdg-open", "/tmp"])

        with patch("utils.platform.sys.platform", "darwin"), patch("utils.platform.subprocess.Popen") as popen:
            open_file("/tmp/song.mp3", reveal=True)
            popen.assert_called_once_with(["open", "-R", "/tmp/song.mp3"])

        with patch("utils.platform.sys.platform", "win32"), patch("utils.platform.subprocess.Popen") as popen:
            open_file("C:\\Music\\song.mp3", reveal=True)
            popen.assert_called_once_with(["explorer", "/select,C:\\Music\\song.mp3"])

    def test_open_file_reports_launch_errors(self):
        with patch("utils.platform.sys.platform", "linux"), patch(
            "utils.platform.subprocess.Popen", side_effect=OSError("missing xdg-open")
        ):
            result = open_file("/tmp/song.mp3")
        self.assertEqual(result, {"success": False, "error": "missing xdg-open"})

    def test_authentication_uses_only_nonempty_cookie_file(self):
        with tempfile.TemporaryDirectory() as directory:
            package_dir = Path(directory) / "package"
            package_dir.mkdir()
            cookie_file = Path(directory) / "www.youtube.com_cookies.txt"
            with patch("utils.auth.__file__", str(package_dir / "auth.py")):
                options = {}
                setup_authentication(options)
                self.assertNotIn("cookiefile", options)

                cookie_file.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
                options = {}
                setup_authentication(options)
                self.assertEqual(options["cookiefile"], str(cookie_file))


if __name__ == "__main__":
    unittest.main()
