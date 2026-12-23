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
