"""Exercise the GTK folder chooser's protection against active jobs."""
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.download_queue import DownloadQueue


def test_folder_selection_is_blocked_if_a_job_arrives_while_dialog_is_open():
    source = Path("native_ui/app.py").read_text(encoding="utf-8")
    app_class = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "DownloaderApp")
    method = next(n for n in app_class.body if isinstance(n, ast.FunctionDef) and n.name == "choose_folder")
    chooser = Mock()
    gtk = SimpleNamespace(FileChooserNative=Mock(return_value=chooser),
                          FileChooserAction=SimpleNamespace(SELECT_FOLDER=1),
                          ResponseType=SimpleNamespace(ACCEPT=1))
    namespace = {"Gtk": gtk}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), "native_ui/app.py", "exec"), namespace)
    app = Mock()
    app.queue = DownloadQueue()
    namespace["choose_folder"](app, None)
    response = chooser.connect.call_args.args[1]
    app.queue.add("url", "mp3", {}, False)
    response(chooser, 1)
    app.downloader.save_settings.assert_not_called()
    chooser.destroy.assert_called_once()


def test_folder_dialog_does_not_open_with_a_pending_job():
    source = Path("native_ui/app.py").read_text(encoding="utf-8")
    app_class = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "DownloaderApp")
    method = next(n for n in app_class.body if isinstance(n, ast.FunctionDef) and n.name == "choose_folder")
    gtk = Mock()
    namespace = {"Gtk": gtk}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), "native_ui/app.py", "exec"), namespace)
    app = Mock()
    app.queue = DownloadQueue()
    app.queue.add("url", "mp3", {}, False)
    namespace["choose_folder"](app, None)
    gtk.FileChooserNative.assert_not_called()
