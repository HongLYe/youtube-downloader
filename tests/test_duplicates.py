from core.duplicates import find_duplicate


def test_duplicate_detected_by_video_id_across_url_formats(tmp_path):
    output = tmp_path / 'song.m4a'
    output.write_bytes(b'audio')
    history = [{'url': 'https://youtu.be/VuREnzyIxns?t=10', 'file_path': str(output), 'title': 'Song'}]
    result = find_duplicate('https://www.youtube.com/watch?v=VuREnzyIxns&list=PL123', history)
    assert result == history[0]


def test_missing_files_and_untrusted_urls_are_not_duplicates(tmp_path):
    history = [{'url': 'https://youtube.com/watch?v=VuREnzyIxns', 'file_path': str(tmp_path / 'missing')}]
    assert find_duplicate('https://youtu.be/VuREnzyIxns', history) is None
    output = tmp_path / 'song.m4a'
    output.write_bytes(b'audio')
    history[0]['file_path'] = str(output)
    assert find_duplicate('https://attacker.example/watch?v=VuREnzyIxns', history) is None
    assert find_duplicate('https://youtube.com/playlist?list=PL123', history) is None
