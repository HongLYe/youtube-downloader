import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.downloader import YouTubeAudioDownloader
from core.validators import is_playlist_url, is_valid_youtube_url, normalize_playlist_url


class DownloadRoutingTests(unittest.TestCase):
    def test_playlist_parameter_on_untrusted_host_is_rejected(self):
        url = 'https://attacker.example/playlist?list=PL123'
        self.assertFalse(is_valid_youtube_url(url))
        self.assertFalse(is_playlist_url(url))

    def test_youtube_video_and_playlist_urls_remain_valid(self):
        self.assertTrue(is_valid_youtube_url('https://www.youtube.com/watch?v=VuREnzyIxns'))
        self.assertTrue(is_valid_youtube_url('https://youtube.com/playlist?list=PL123'))

    def test_download_rejects_unsupported_output_format(self):
        result = self.downloader.download_audio('https://youtube.com/watch?v=VuREnzyIxns', format='../unexpected')
        self.assertFalse(result['success'])
        self.assertEqual(result['error'], 'Unsupported audio format')
        self.assertEqual(result['error_code'], 'VALIDATION_ERROR')

    def test_circuit_breaker_returns_structured_retry_information(self):
        for _ in range(self.downloader._circuit_threshold):
            self.downloader._record_failure('download_audio')

        result = self.downloader.download_audio('https://youtube.com/watch?v=VuREnzyIxns')

        self.assertFalse(result['success'])
        self.assertEqual(result['error_code'], 'SERVICE_UNAVAILABLE')
        self.assertGreater(result['retry_after'], 0)

    def test_circuit_breaker_resets_after_cooldown(self):
        self.downloader._circuit_open = True
        self.downloader._failure_count = self.downloader._circuit_threshold
        self.downloader._last_failure_time = 10.0

        with patch('core.downloader.time.monotonic', return_value=41.0):
            self.downloader._check_circuit_breaker('download_audio')

        self.assertFalse(self.downloader._circuit_open)
        self.assertEqual(self.downloader._failure_count, 0)

    def test_ytdlp_video_failure_is_classified(self):
        with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            factory.return_value.__enter__.return_value.extract_info.side_effect = RuntimeError('Video unavailable')
            result = self.downloader.get_video_info('https://youtube.com/watch?v=VuREnzyIxns')

        self.assertFalse(result['success'])
        self.assertEqual(result['error_code'], 'NOT_FOUND')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': self.temp.name}):
            self.downloader = YouTubeAudioDownloader(self.temp.name, state_dir=self.temp.name)

    def test_video_with_mix_context_is_not_routed_to_playlist(self):
        url = 'https://www.youtube.com/watch?v=VuREnzyIxns&list=RDVuREnzyIxns'
        with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            factory.return_value.__enter__.return_value.extract_info.return_value = {'title': 'Song'}
            result = self.downloader.get_video_info(url, playlist=False)
        self.assertTrue(result['success'])
        self.assertTrue(factory.call_args.args[0]['noplaylist'])

    def test_mix_watch_url_is_preserved_for_playlist(self):
        url = 'https://www.youtube.com/watch?v=VuREnzyIxns&list=RDVuREnzyIxns'
        self.assertEqual(normalize_playlist_url(url), url)

    def test_mix_playlist_link_uses_seed_video(self):
        url = 'https://youtube.com/playlist?list=RDVuREnzyIxns&playnext=1&si=9i6SPkI-yWHMP8pq'
        self.assertEqual(normalize_playlist_url(url), 'https://www.youtube.com/watch?v=VuREnzyIxns&list=RDVuREnzyIxns')

    def test_mix_without_recognizable_seed_is_not_guessed(self):
        url = 'https://youtube.com/playlist?list=RDAMVMVuREnzyIxns'
        self.assertEqual(normalize_playlist_url(url), 'https://www.youtube.com/playlist?list=RDAMVMVuREnzyIxns')

    def test_regular_playlist_is_normalized(self):
        self.assertEqual(normalize_playlist_url('https://www.youtube.com/watch?v=VuREnzyIxns&list=PL123'), 'https://www.youtube.com/playlist?list=PL123')

    def test_mix_playlist_preview_uses_watch_url(self):
        url = 'https://www.youtube.com/watch?v=VuREnzyIxns&list=RDVuREnzyIxns'
        with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            extractor = factory.return_value.__enter__.return_value
            extractor.extract_info.return_value = {'title': 'Mix', 'thumbnail': 'image', 'entries': [{'id': 'song'}]}
            result = self.downloader.get_video_info(url, playlist=True)
        self.assertTrue(result['success'])
        extractor.extract_info.assert_called_once_with(url, download=False)
        self.assertFalse(factory.call_args.args[0]['noplaylist'])

    def test_mix_preview_without_thumbnail_uses_one_bounded_request(self):
        url = 'https://youtube.com/playlist?list=RDVuREnzyIxns'
        with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            extractor = factory.return_value.__enter__.return_value
            extractor.extract_info.return_value = {'title': 'Mix', 'entries': [{'id': 'song'}]}
            result = self.downloader.get_playlist_info(url)
        self.assertTrue(result['success'])
        self.assertEqual(extractor.extract_info.call_count, 1)
        self.assertEqual(factory.call_args.args[0]['playlistend'], 50)

    def test_regular_playlist_preview_has_no_mix_limit(self):
        with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            factory.return_value.__enter__.return_value.extract_info.return_value = {'title': 'List', 'entries': []}
            self.downloader.get_playlist_info('https://youtube.com/playlist?list=PL123')
        self.assertNotIn('playlistend', factory.call_args.args[0])

    def test_mix_download_uses_same_limit_as_preview(self):
        url = 'https://youtube.com/playlist?list=RDVuREnzyIxns'
        info = {'success': True, 'data': {'title': 'Mix', 'video_count': 1, 'thumbnail': ''}}
        with patch.object(self.downloader, 'get_playlist_info', return_value=info), patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            factory.return_value.__enter__.return_value.extract_info.return_value = {'entries': []}
            self.downloader.download_playlist(url)
        self.assertEqual(factory.call_args.args[0]['playlistend'], 50)

    def test_playlist_history_counts_only_files_that_exist(self):
        info = {'success': True, 'data': {'title': 'Playlist', 'video_count': 2, 'thumbnail': ''}}
        folder = Path(self.downloader.song_dir) / 'Playlist'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'first_one.m4a').write_bytes(b'audio')
        entries = [
            {'title': 'first', 'id': 'one', 'filepath': str(folder / 'first_one.m4a'), 'webpage_url': 'https://youtube.com/watch?v=one'},
            {'title': 'second', 'id': 'two', 'webpage_url': 'https://youtube.com/watch?v=two'},
        ]
        with patch.object(self.downloader, 'get_playlist_info', return_value=info), patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            extractor = factory.return_value.__enter__.return_value
            def finish(*_args, **_kwargs):
                for entry in entries:
                    extractor.add_post_processor.call_args.args[0].run(entry)
                return {'entries': entries}
            extractor.extract_info.side_effect = finish
            result = self.downloader.download_playlist('https://youtube.com/playlist?list=PL123')

        self.assertTrue(result['success'])
        self.assertEqual(result['data']['video_count'], 1)
        self.assertEqual(len(self.downloader.get_download_history()), 1)
        self.assertEqual(self.downloader.get_download_history()[0]['title'], 'first')

    def test_dot_playlist_title_stays_inside_download_folder(self):
        info = {'success': True, 'data': {'title': '..', 'video_count': 0, 'thumbnail': ''}}
        with patch.object(self.downloader, 'get_playlist_info', return_value=info), patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
            factory.return_value.__enter__.return_value.extract_info.return_value = {'entries': []}
            self.downloader.download_playlist('https://youtube.com/playlist?list=PL123')

        self.assertTrue((Path(self.downloader.song_dir) / 'playlist').is_dir())

    def test_download_video_with_playlist_context(self):
        url = 'https://www.youtube.com/watch?v=VuREnzyIxns&list=RDVuREnzyIxns'
        with patch.object(self.downloader, 'get_video_info', return_value={'success': False, 'error': 'stop'}) as info, patch.object(self.downloader, 'download_playlist') as playlist:
            self.downloader.download_audio(url, playlist=False)
        playlist.assert_not_called()
        info.assert_called_once()

    def test_ctrl_c_exits_without_traceback(self):
        import sys
        from types import ModuleType

        import main
        app_module = ModuleType('native_ui.app')
        app_module.DownloaderApp = lambda: type('App', (), {'run': lambda self, args: (_ for _ in ()).throw(KeyboardInterrupt())})()
        with patch('shutil.which', return_value='/usr/bin/ffmpeg'), patch.dict(sys.modules, {'native_ui.app': app_module}):
            self.assertEqual(main.main(), 130)


if __name__ == '__main__':
    unittest.main()


def test_playlist_preview_exposes_original_track_positions(tmp_path):
    with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': str(tmp_path)}):
        downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
        factory.return_value.__enter__.return_value.extract_info.return_value = {
            'title': 'Playlist', 'entries': [{'id': 'a', 'title': 'First', 'duration': 62}, None, {'id': 'c', 'title': 'Third'}]
        }
        result = downloader.get_playlist_info('https://youtube.com/playlist?list=PL123')
    assert [(item['position'], item['title']) for item in result['data']['tracks']] == [(1, 'First'), (3, 'Third')]
    assert result['data']['tracks'][0]['duration'] == '1:02'


def test_selected_playlist_positions_are_passed_to_ytdlp(tmp_path):
    with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': str(tmp_path)}):
        downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    info = {'success': True, 'data': {'title': 'Playlist', 'video_count': 3, 'thumbnail': ''}}
    with patch.object(downloader, 'get_playlist_info', return_value=info), patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
        factory.return_value.__enter__.return_value.extract_info.return_value = {'entries': []}
        downloader.download_playlist('https://youtube.com/playlist?list=PL123', options={'playlist_items': [1, 3]})
    assert factory.call_args.args[0]['playlist_items'] == '1,3'


def test_playlist_preview_keeps_tracks_when_entries_are_an_iterator(tmp_path):
    with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': str(tmp_path)}):
        downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    with patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
        factory.return_value.__enter__.return_value.extract_info.return_value = {
            'title': 'Playlist', 'entries': iter([{'id': 'a', 'title': 'First'}, {'id': 'b', 'title': 'Second'}])
        }
        result = downloader.get_playlist_info('https://youtube.com/playlist?list=PL123')
    assert result['data']['video_count'] == 2
    assert [track['title'] for track in result['data']['tracks']] == ['First', 'Second']


def test_playlist_size_uses_only_unique_finalized_files(tmp_path):
    downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    folder = Path(downloader.song_dir) / 'Playlist'
    folder.mkdir(parents=True)
    first = folder / 'first.m4a'
    second = folder / 'second.m4a'
    first.write_bytes(b'a' * 1024)
    second.write_bytes(b'b' * 2048)
    (folder / 'unrelated.m4a').write_bytes(b'x' * 8192)
    nested = folder / 'nested'
    nested.mkdir()
    (nested / 'other.m4a').write_bytes(b'x' * 8192)
    info = {'success': True, 'data': {'title': 'Playlist', 'video_count': 3, 'thumbnail': ''}}
    with patch.object(downloader, 'get_playlist_info', return_value=info), patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
        extractor = factory.return_value.__enter__.return_value
        def finish(*args, **kwargs):
            processor = extractor.add_post_processor.call_args.args[0]
            for path in (first, first, second):
                processor.run({'filepath': str(path), 'title': path.stem})
            factory.call_args.args[0]['logger'].error('One item failed')
            return {'entries': []}
        extractor.extract_info.side_effect = finish
        result = downloader.download_playlist('https://youtube.com/playlist?list=PL123')
    assert result['success']
    assert result['data']['size'] == '3.0 KB'
    assert result['data']['video_count'] == 2


def test_playlist_size_is_unknown_if_finalized_file_disappears(tmp_path):
    downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    folder = Path(downloader.song_dir) / 'Playlist'
    folder.mkdir(parents=True)
    track = folder / 'track.m4a'
    track.write_bytes(b'audio')
    (folder / 'unrelated.m4a').write_bytes(b'unrelated')
    info = {'success': True, 'data': {'title': 'Playlist', 'video_count': 1, 'thumbnail': ''}}
    with patch.object(downloader, 'get_playlist_info', return_value=info), patch('core.downloader.yt_dlp.YoutubeDL') as factory, patch('core.downloader.setup_authentication'):
        extractor = factory.return_value.__enter__.return_value
        def finish(*args, **kwargs):
            extractor.add_post_processor.call_args.args[0].run({'filepath': str(track)})
            track.unlink()
            return {'entries': []}
        extractor.extract_info.side_effect = finish
        result = downloader.download_playlist('https://youtube.com/playlist?list=PL123')
    assert result['success']
    assert result['data']['size'] == 'Unknown size'
