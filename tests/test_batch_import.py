from core.batch_import import parse_batch


def test_batch_keeps_valid_entries_and_reports_invalid_lines():
    valid, errors = parse_batch(' https://youtu.be/VuREnzyIxns \n\nnot-a-url\nhttps://youtube.com/playlist?list=PL123\n')
    assert valid == [('https://youtu.be/VuREnzyIxns', False), ('https://youtube.com/playlist?list=PL123', True)]
    assert errors == [(3, 'not-a-url')]


def test_batch_ignores_playlist_context_on_video_links():
    valid, errors = parse_batch('https://youtube.com/watch?v=VuREnzyIxns&list=PL123')
    assert valid == [('https://youtube.com/watch?v=VuREnzyIxns&list=PL123', False)]
    assert errors == []
