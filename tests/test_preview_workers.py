import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from core.validators import is_valid_youtube_url


def app_methods(*names):
    tree = ast.parse(Path('native_ui/app.py').read_text())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'DownloaderApp')
    methods = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {'is_valid_youtube_url': is_valid_youtube_url}
    exec(compile(ast.fix_missing_locations(ast.Module(body=methods, type_ignores=[])), 'native_ui/app.py', 'exec'), namespace)
    return namespace


def test_previews_are_coalesced_per_page_and_do_not_use_download_workers():
    methods = app_methods('fetch_info', '_start_preview', '_preview_finished')
    callbacks = []
    methods['fetch_info'].__globals__['GLib'] = SimpleNamespace(idle_add=lambda *args: callbacks.append(args))
    app = SimpleNamespace(
        inputs={'download': SimpleNamespace(get_text=lambda: 'https://youtu.be/VuREnzyIxns'),
                'playlist': SimpleNamespace(get_text=lambda: 'https://youtube.com/playlist?list=PL123')},
        preview_generation={'download': 0, 'playlist': 0}, preview_active={'download': False, 'playlist': False},
        preview_pending={'download': None, 'playlist': None}, preview_workers=Mock(), workers=Mock(),
        downloader=SimpleNamespace(get_video_info=Mock(return_value={'success': True, 'data': {}})),
        status=Mock(), closing=False, show_info=Mock())
    app._start_preview = lambda *args: methods['_start_preview'](app, *args)
    app._preview_finished = lambda *args: methods['_preview_finished'](app, *args)
    for _ in range(100):
        methods['fetch_info'](app, 'download')
    methods['fetch_info'](app, 'playlist')
    assert app.preview_workers.submit.call_count == 2
    app.workers.submit.assert_not_called()
    runs = [call.args[0] for call in app.preview_workers.submit.call_args_list]
    runs[0]()
    callback, *args = callbacks.pop(0)
    callback(*args)
    assert app.preview_workers.submit.call_count == 3
    assert app.show_info.call_count == 0
    runs[1]()
    callback, *args = callbacks.pop(0)
    callback(*args)
    assert app.show_info.call_args.args[0] == 'playlist'


def test_preview_callback_ignores_shutdown():
    methods = app_methods('_preview_finished')
    app = SimpleNamespace(closing=True, show_info=Mock(), preview_active={'download': True},
                          preview_pending={'download': None}, _start_preview=Mock())
    assert methods['_preview_finished'](app, 'download', 'url', 1, {}) is False
    app.show_info.assert_not_called()
    app._start_preview.assert_not_called()
