from core.download_queue import DownloadQueue


def test_jobs_run_in_order_and_retry_failure():
    queue = DownloadQueue()
    first = queue.add('first', 'm4a', {}, False)
    second = queue.add('second', 'mp3', {}, True)
    assert queue.start_next() is first
    assert queue.start_next() is None
    assert second.state == 'queued'
    queue.finish(first, {'success': False, 'error': 'network'})
    assert first.state == 'failed'
    assert queue.retry(first)
    assert queue.start_next() is second
    queue.finish(second, {'success': True})
    assert second.state == 'completed'
    assert queue.start_next() is first
    queue.finish(first, {'success': True})
    assert first.state == 'completed'


def test_cancellation_of_queued_and_running_jobs():
    queue = DownloadQueue()
    running = queue.add('first', 'm4a', {}, False)
    queued = queue.add('second', 'm4a', {}, False)
    queue.start_next()
    assert queue.cancel(queued)
    assert queued.state == 'cancelled'
    assert queue.cancel(running)
    assert running.cancel_event.is_set()
    queue.finish(running, {'success': False, 'cancelled': True})
    assert running.state == 'cancelled'
    assert queue.start_next() is None
    assert not queue.retry(running)


def test_downloader_cancel_hook_stops_transfer(tmp_path):
    from threading import Event
    from unittest.mock import patch

    from core.downloader import YouTubeAudioDownloader

    cancel = Event()
    with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': str(tmp_path)}):
        downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    info = {'success': True, 'data': {'title': 'Song', 'duration': '1:00', 'thumbnail': ''}}
    with patch.object(downloader, 'get_video_info', return_value=info), \
         patch('core.downloader.setup_authentication'), \
         patch('core.downloader.yt_dlp.YoutubeDL') as factory:
        def transfer(url, download):
            cancel.set()
            factory.call_args.args[0]['progress_hooks'][0]({'status': 'downloading'})
        factory.return_value.__enter__.return_value.extract_info.side_effect = transfer
        result = downloader.download_audio('https://youtube.com/watch?v=VuREnzyIxns', options={'_cancel_event': cancel})
    assert result.get('cancelled') is True
    assert downloader.get_download_history() == []


def test_cancel_before_playlist_metadata_does_not_start_network(tmp_path):
    from threading import Event
    from unittest.mock import patch

    from core.downloader import YouTubeAudioDownloader

    cancel = Event()
    cancel.set()
    with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': str(tmp_path)}):
        downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    with patch.object(downloader, 'get_playlist_info') as metadata:
        result = downloader.download_audio('https://youtube.com/playlist?list=PL123', options={'_cancel_event': cancel}, playlist=True)
    assert result.get('cancelled') is True
    metadata.assert_not_called()


def test_cancel_during_postprocessing_is_reported(tmp_path):
    from threading import Event
    from unittest.mock import patch

    from core.downloader import YouTubeAudioDownloader

    cancel = Event()
    with patch.object(YouTubeAudioDownloader, 'load_settings', return_value={'download_folder': str(tmp_path)}):
        downloader = YouTubeAudioDownloader(str(tmp_path), state_dir=str(tmp_path))
    info = {'success': True, 'data': {'title': 'Song', 'duration': '1:00', 'thumbnail': ''}}
    with patch.object(downloader, 'get_video_info', return_value=info), \
         patch('core.downloader.setup_authentication'), \
         patch('core.downloader.yt_dlp.YoutubeDL') as factory:
        def transfer(url, download):
            cancel.set()
            factory.call_args.args[0]['postprocessor_hooks'][0]({'status': 'started'})
        factory.return_value.__enter__.return_value.extract_info.side_effect = transfer
        result = downloader.download_audio('https://youtube.com/watch?v=VuREnzyIxns', options={'_cancel_event': cancel})
    assert result.get('cancelled') is True
    assert downloader.get_download_history() == []


def test_scheduled_jobs_wait_without_blocking_ready_jobs():
    queue = DownloadQueue()
    later = queue.add('later', 'm4a', {}, False, scheduled_at=200)
    ready = queue.add('now', 'm4a', {}, False)
    assert queue.start_next(now=100) is ready
    queue.finish(ready, {'success': True})
    assert queue.start_next(now=199) is None
    assert later.state == 'queued'
    assert queue.start_next(now=200) is later


def test_cancel_scheduled_job_prevents_start():
    queue = DownloadQueue()
    job = queue.add('later', 'm4a', {}, False, scheduled_at=200)
    assert queue.cancel(job)
    assert queue.start_next(now=300) is None


def test_pending_jobs_track_queued_active_and_finished_states():
    queue = DownloadQueue()
    assert not queue.has_pending_jobs()
    job = queue.add("https://example.com", "mp3", {}, False)
    assert queue.has_pending_jobs()
    queue.start_next()
    assert queue.has_pending_jobs()
    queue.finish(job, {"success": True})
    assert not queue.has_pending_jobs()


def test_remove_finished_jobs_preserves_pending_and_active_jobs():
    queue = DownloadQueue()
    finished = queue.add('finished', 'm4a', {}, False)
    queue.start_next()
    queue.finish(finished, {'success': True})
    active = queue.add('active', 'm4a', {}, False)
    queue.start_next()
    queued = queue.add('queued', 'm4a', {}, False)
    cancelled = queue.add('cancelled', 'm4a', {}, False)
    queue.cancel(cancelled)
    assert queue.remove_finished() == 2
    assert queue.jobs == [active, queued]
    assert queue.active is active
