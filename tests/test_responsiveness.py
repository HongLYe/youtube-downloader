import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import MethodType, SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from core.download_queue import DownloadQueue
from core.downloader import METADATA_SOCKET_TIMEOUT, YouTubeAudioDownloader


def test_metadata_requests_have_network_timeouts(tmp_path):
    downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
        factory.return_value.__enter__.return_value.extract_info.return_value = {'entries': []}
        downloader.get_video_info('https://youtu.be/VuREnzyIxns')
        downloader.get_playlist_info('https://youtube.com/playlist?list=PL123')
    assert factory.call_count == 2
    assert all(call.args[0]['socket_timeout'] == METADATA_SOCKET_TIMEOUT for call in factory.call_args_list)
    assert all(call.args[0]['retries'] == 1 for call in factory.call_args_list)


def test_batch_limit_rejects_before_parsing():
    from tests.test_preview_workers import app_methods

    method = app_methods('add_batch')['add_batch']
    method.__globals__.update(MAX_BATCH_CHARS=1_000_000, MAX_BATCH_LINES=200, parse_batch=Mock())
    buffer = Mock()
    buffer.get_text.return_value = '\n'.join(['https://youtu.be/VuREnzyIxns'] * 201)
    app = SimpleNamespace(batch_input=SimpleNamespace(get_buffer=lambda: buffer), batch_errors=Mock())
    method(app)
    method.__globals__['parse_batch'].assert_not_called()
    assert '200' in app.batch_errors.set_label.call_args.args[0]
    buffer.get_text.return_value = 'é' * 500_001
    method(app)
    method.__globals__['parse_batch'].assert_not_called()


def test_batch_accepts_200_lines():
    from core.batch_import import parse_batch
    from tests.test_preview_workers import app_methods

    method = app_methods('add_batch')['add_batch']
    method.__globals__.update(MAX_BATCH_CHARS=1_000_000, MAX_BATCH_LINES=200, parse_batch=parse_batch)
    buffer = Mock()
    buffer.get_text.return_value = '\n'.join(['https://youtu.be/VuREnzyIxns'] * 200)
    app = SimpleNamespace(batch_input=SimpleNamespace(get_buffer=lambda: buffer), batch_errors=Mock(),
                          cover=True, metadata=True, downloader=SimpleNamespace(settings={}), format='m4a',
                          queue=DownloadQueue(), status=Mock(), refresh_queue=Mock(), start_next_job=Mock())
    method(app)
    assert len(app.queue.jobs) == 200
    app.start_next_job.assert_called_once()


def gtk_app_module(require_display=False):
    gi = pytest.importorskip('gi')
    gi.require_version('Gtk', '4.0')
    gi.require_version('Gdk', '4.0')
    from gi.repository import Gdk, Gtk
    if require_display and (not Gtk.init_check() or Gdk.Display.get_default() is None):
        pytest.skip('GTK display unavailable')
    from native_ui import app
    return app, Gtk


def test_gtk_queue_reuses_unchanged_rows_and_preserves_order():
    module, Gtk = gtk_app_module(require_display=True)
    queue = DownloadQueue()
    first = queue.add('first', 'm4a', {}, False)
    second = queue.add('second', 'm4a', {}, False)
    left, right = Gtk.Box(), Gtk.Box()
    app = SimpleNamespace(queue=queue, queue_lists={'download': left, 'playlist': right},
                          queue_rows={'download': {}, 'playlist': {}}, queue_empty={},
                          cancel_job=Mock(), retry_job=Mock())
    module.DownloaderApp.refresh_queue(app)
    originals = {name: {job: row[0] for job, row in rows.items()} for name, rows in app.queue_rows.items()}
    queue.start_next()
    module.DownloaderApp.refresh_queue(app)
    for name, container in app.queue_lists.items():
        assert app.queue_rows[name][second][0] is originals[name][second]
        assert app.queue_rows[name][first][0] is not originals[name][first]
        assert container.get_first_child() is app.queue_rows[name][first][0]
        assert container.get_last_child() is app.queue_rows[name][second][0]
    queue.finish(first, {'success': False, 'error': 'failed'})
    queue.retry(first)
    module.DownloaderApp.refresh_queue(app)
    assert left.get_first_child() is app.queue_rows['download'][second][0]
    assert left.get_last_child() is app.queue_rows['download'][first][0]


def test_gtk_preview_flood_keeps_download_capacity_and_latest_results():
    module, _ = gtk_app_module()
    from gi.repository import GLib

    release = Event()
    started = [Event(), Event()]
    download_started = Event()
    seen = []
    def get_info(url, playlist=False):
        if not release.is_set():
            started[1 if playlist else 0].set()
            assert release.wait(5)
        return {'success': True, 'data': {}}
    app = SimpleNamespace(
        inputs={'download': SimpleNamespace(get_text=lambda: 'https://youtu.be/VuREnzyIxns'),
                'playlist': SimpleNamespace(get_text=lambda: 'https://youtube.com/playlist?list=PL123')},
        preview_generation={'download': 0, 'playlist': 0}, preview_active={'download': False, 'playlist': False},
        preview_pending={'download': None, 'playlist': None}, downloader=SimpleNamespace(get_video_info=get_info),
        status=Mock(), closing=False, show_info=lambda *args: seen.append(args))
    for name in ('fetch_info', '_start_preview', '_preview_finished'):
        setattr(app, name, MethodType(getattr(module.DownloaderApp, name), app))
    with ThreadPoolExecutor(max_workers=2) as preview_workers, ThreadPoolExecutor(max_workers=2) as workers:
        app.preview_workers, app.workers = preview_workers, workers
        app.fetch_info('download')
        app.fetch_info('playlist')
        try:
            assert all(event.wait(2) for event in started)
            for _ in range(100):
                app.fetch_info('download')
            workers.submit(download_started.set)
            assert download_started.wait(2)
        finally:
            release.set()
        context = GLib.MainContext.default()
        deadline = time.monotonic() + 5
        while len(seen) < 2 and time.monotonic() < deadline:
            while context.pending():
                context.iteration(False)
            time.sleep(0.005)
    assert {result[0] for result in seen} == {'download', 'playlist'}
    assert next(result[2] for result in seen if result[0] == 'download') == 101


def test_queue_updates_only_changed_rows_and_reorders_retries():
    from tests.test_preview_workers import app_methods

    class Widget:
        def __init__(self):
            self.children = []
            self.parent = None
        def append(self, child):
            self.children.append(child)
            child.parent = self
        def remove(self, child):
            self.children.remove(child)
            child.parent = None
        def get_prev_sibling(self):
            index = self.parent.children.index(self)
            return self.parent.children[index - 1] if index else None
        def reorder_child_after(self, child, previous):
            self.children.remove(child)
            index = self.children.index(previous) + 1 if previous else 0
            self.children.insert(index, child)
        def set_hexpand(self, value):
            pass

    method = app_methods('refresh_queue')['refresh_queue']
    method.__globals__.update(box=lambda *args: Widget(), label=lambda *args: Widget(),
                              button=lambda *args: Widget(), time=time)
    queue = DownloadQueue()
    first = queue.add('first', 'm4a', {}, False)
    second = queue.add('second', 'm4a', {}, False)
    container = Widget()
    app = SimpleNamespace(queue=queue, queue_lists={'download': container}, queue_rows={'download': {}},
                          queue_empty={}, cancel_job=Mock(), retry_job=Mock())
    method(app)
    original = app.queue_rows['download'][second][0]
    queue.start_next()
    method(app)
    assert app.queue_rows['download'][second][0] is original
    queue.finish(first, {'success': False, 'error': 'failed'})
    queue.retry(first)
    method(app)
    assert container.children == [app.queue_rows['download'][second][0], app.queue_rows['download'][first][0]]
