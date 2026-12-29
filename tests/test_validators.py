from core.validators import clean_url, is_playlist_url, is_valid_youtube_url


def test_video_url_validation():
    assert is_valid_youtube_url("https://youtu.be/VuREnzyIxns")
    assert is_valid_youtube_url("https://m.youtube.com/watch?v=VuREnzyIxns")
    assert is_valid_youtube_url("https://youtube-nocookie.com/embed/VuREnzyIxns")
    assert not is_valid_youtube_url("ftp://youtube.com/watch?v=VuREnzyIxns")
    assert not is_valid_youtube_url("https://youtube.com.evil.example/watch?v=VuREnzyIxns")
    assert not is_valid_youtube_url("")


def test_playlist_url_validation():
    assert is_playlist_url("https://youtube.com/playlist?list=PL_123-abc")
    assert not is_playlist_url("https://youtube.com/watch?v=VuREnzyIxns")
    assert not is_playlist_url("https://youtube.com/playlist?list=bad%2Fid")
    assert not is_playlist_url("https://evil.example/playlist?list=PL123")


def test_clean_url():
    assert clean_url("  https://youtube.com/  ") == "https://youtube.com/"
    assert clean_url(None) == ""


def test_supported_video_url_shapes_and_query_order():
    for url in (
        'youtube.com/watch?feature=share&v=VuREnzyIxns',
        'https://music.youtube.com/watch?v=VuREnzyIxns&list=PL123',
        'https://youtu.be/VuREnzyIxns?t=12',
        'https://youtube.com/shorts/VuREnzyIxns',
        'https://youtube.com/live/VuREnzyIxns',
        'https://youtube.com/embed/VuREnzyIxns',
        'https://youtube.com/v/VuREnzyIxns',
    ):
        assert is_valid_youtube_url(url), url


def test_malformed_video_identifiers_and_paths_are_rejected():
    for url in (
        'https://youtube.com/watch?v=!!!!!!!!!!!',
        'https://youtube.com/watch?v=VuREnzyIxnsEXTRA',
        'https://youtu.be/VuREnzyIxn',
        'https://youtube.com/shorts/VuREnzyIxns/extra',
        'https://youtube.com/watch?v=invalid&list=PL123',
        'https://youtube.com/random/VuREnzyIxns',
        'https://youtube.com.evil.example/watch?v=VuREnzyIxns',
        'https://[invalid',
    ):
        assert not is_valid_youtube_url(url), url


def test_batch_and_duplicate_lookup_share_video_validation(tmp_path):
    from core.batch_import import parse_batch
    from core.duplicates import find_duplicate

    video = 'https://youtube.com/shorts/VuREnzyIxns'
    invalid = 'https://youtube.com/watch?v=VuREnzyIxnsEXTRA'
    valid, errors = parse_batch(video + '\n' + invalid)
    assert valid == [(video, False)]
    assert errors == [(2, invalid)]
    path = tmp_path / 'track.m4a'
    path.write_bytes(b'audio')
    history = [{'url': video, 'file_path': str(path)}]
    assert find_duplicate('https://youtu.be/VuREnzyIxns', history) == history[0]
    assert find_duplicate(invalid, history) is None
