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
