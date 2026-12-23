"""Audio format choices and FFmpeg capability checks."""

from unittest.mock import patch

from core.audio_formats import output_extension, validate_audio_options


def test_vorbis_output_uses_ogg_extension():
    assert output_extension("vorbis") == "ogg"
    assert output_extension("flac") == "flac"


def test_supported_formats_and_quality_are_validated():
    with patch("core.audio_formats.available_encoders", return_value={"libvorbis", "flac", "pcm_s16le"}):
        assert validate_audio_options("vorbis", "128") is None
        assert validate_audio_options("flac", "best") is None
        assert validate_audio_options("wav", "best") is None
        assert validate_audio_options("wav", "320") is not None
        assert validate_audio_options("vorbis", "42") is not None
        assert validate_audio_options("mp3", "192") is not None
        assert validate_audio_options("not-a-format", "best") is not None
