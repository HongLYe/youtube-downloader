"""Prevent a stale playlist preview from misleading the download action."""
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.download_queue import DownloadQueue
from core.validators import is_valid_youtube_url


def test_changed_playlist_url_does_not_download_with_stale_selection():
    source = Path('native_ui/app.py').read_text(encoding='utf-8')
    app_class = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == 'DownloaderApp')
    method = next(node for node in app_class.body if isinstance(node, ast.FunctionDef) and node.name == 'start_download')
    namespace = {'is_valid_youtube_url': is_valid_youtube_url}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), 'native_ui/app.py', 'exec'), namespace)
    app = Mock()
    app.inputs = {'playlist': SimpleNamespace(get_text=lambda: 'https://youtube.com/playlist?list=PLnew')}
    app.playlist_preview_url = 'https://youtube.com/playlist?list=PLold'
    app.playlist_checks = [(1, SimpleNamespace(get_active=lambda: True))]
    app.queue = DownloadQueue()
    namespace['start_download'](app, 'playlist')
    assert app.queue.jobs == []
    assert 'preview' in app.status.set_label.call_args.args[0].lower()
