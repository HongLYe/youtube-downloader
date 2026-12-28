import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from core.download_queue import DownloadQueue
from core.validators import is_valid_youtube_url


def method(name):
    tree = ast.parse(Path('native_ui/app.py').read_text())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'DownloaderApp')
    func = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == name)
    namespace = {'is_valid_youtube_url': is_valid_youtube_url}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[func], type_ignores=[])), 'native_ui/app.py', 'exec'), namespace)
    return namespace[name]


def test_failed_switch_save_restores_control():
    app = Mock()
    app.downloader.settings = {'high_quality': False}
    app.downloader.save_settings.return_value = False
    switch = Mock()
    switch.get_active.return_value = True
    method('save_switch')(app, switch, None, 'high_quality')
    switch.set_active.assert_called_once_with(False)
    app.download_quality.set_selected.assert_not_called()


def test_high_quality_updates_both_dropdowns_after_save():
    app = Mock()
    app.downloader.settings = {'high_quality': False}
    app.downloader.save_settings.return_value = True
    switch = Mock()
    switch.get_active.return_value = True
    method('save_switch')(app, switch, None, 'high_quality')
    app.download_quality.set_selected.assert_called_once_with(2)
    app.playlist_quality.set_selected.assert_called_once_with(2)


@pytest.mark.parametrize('audio_format', ['flac', 'wav'])
@pytest.mark.parametrize('active', [True, False])
def test_high_quality_keeps_best_for_lossless(audio_format, active):
    app = Mock()
    app.format = audio_format
    app.downloader.settings = {'high_quality': not active}
    app.downloader.save_settings.return_value = True
    switch = Mock()
    switch.get_active.return_value = active
    method('save_switch')(app, switch, None, 'high_quality')
    app.download_quality.set_selected.assert_called_once_with(4)
    app.playlist_quality.set_selected.assert_called_once_with(4)


def test_redownload_lossless_uses_best():
    app = Mock()
    app.inputs = {'download': SimpleNamespace(get_text=lambda: '')}
    app.download_quality.get_selected.return_value = 1
    app.download_subtitles.get_active.return_value = False
    app.schedule_inputs = {'download': SimpleNamespace(get_text=lambda: '')}
    app.downloader.settings = {}
    app.queue = DownloadQueue()
    method('start_download')(app, 'download', 'https://youtube.com/watch?v=VuREnzyIxns', 'flac')
    assert app.queue.jobs[0].options['quality'] == 'best'


def test_history_filter_supports_all_formats():
    app = Mock()
    dropdown = Mock()
    dropdown.get_selected.return_value = 3
    method('change_filter')(app, dropdown, None)
    assert app.history_filter == 'VORBIS'


def test_failed_theme_save_does_not_change_theme():
    app = Mock()
    app.downloader.save_settings.return_value = False
    method('set_theme')(app, 'dark')
    app.apply_theme.assert_not_called()


def test_failed_preset_folder_save_does_not_apply_controls():
    app = Mock()
    app.queue.jobs = []
    app.preset_names.return_value = ['Choose a preset', 'Phone']
    app.download_preset_list.get_selected.return_value = 1
    app.downloader.settings = {'presets': {'Phone': {'format': 'mp3', 'quality': '192', 'cover': True, 'metadata': True, 'folder': '/tmp'}}}
    app.downloader.save_settings.return_value = False
    function = method('apply_preset')
    function.__globals__['build_preset'] = lambda *args: dict(zip(('format', 'quality', 'cover', 'metadata', 'folder'), args, strict=True))
    function(app, 'download')
    app.folder_label.set_label.assert_not_called()
    app.download_format.set_selected.assert_not_called()


def test_all_history_filters_map_to_supported_formats():
    app = Mock()
    dropdown = Mock()
    for index, expected in enumerate(('All', 'M4A', 'MP3', 'VORBIS', 'FLAC', 'WAV')):
        dropdown.get_selected.return_value = index
        method('change_filter')(app, dropdown, None)
        assert app.history_filter == expected


def test_lossy_redownload_keeps_selected_quality():
    app = Mock()
    app.download_quality.get_selected.return_value = 1
    app.download_subtitles.get_active.return_value = False
    app.schedule_inputs = {'download': SimpleNamespace(get_text=lambda: '')}
    app.downloader.settings = {}
    app.queue = DownloadQueue()
    method('start_download')(app, 'download', 'https://youtube.com/watch?v=VuREnzyIxns', 'mp3')
    assert app.queue.jobs[0].options['quality'] == '192'


def test_startup_folder_error_is_shown_in_dialog():
    app = Mock()
    app.props.active_window = None
    function = method('do_activate')
    window = Mock()
    dialog = Mock()
    function.__globals__['YouTubeAudioDownloader'] = Mock(side_effect=OSError('folder unavailable'))
    function.__globals__['Adw'] = SimpleNamespace(ApplicationWindow=Mock(return_value=window), MessageDialog=Mock(return_value=dialog))
    function(app)
    window.present.assert_called_once()
    dialog.present.assert_called_once()
    assert 'folder unavailable' in function.__globals__['Adw'].MessageDialog.call_args.kwargs['body']
