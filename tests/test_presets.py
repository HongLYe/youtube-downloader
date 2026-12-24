"""Presets preserve reusable download choices."""

import pytest

from core.presets import build_preset


def test_preset_keeps_supported_settings(tmp_path):
    preset = build_preset("flac", "best", True, False, str(tmp_path))
    assert preset == {"format": "flac", "quality": "best", "cover": True, "metadata": False, "folder": str(tmp_path)}


@pytest.mark.parametrize("audio_format,quality", [("bad", "192"), ("flac", "128"), ("mp3", "bad")])
def test_preset_rejects_invalid_choices(tmp_path, audio_format, quality):
    with pytest.raises(ValueError):
        build_preset(audio_format, quality, True, True, str(tmp_path))


def test_preset_requires_existing_folder(tmp_path):
    with pytest.raises(ValueError):
        build_preset("mp3", "192", True, True, str(tmp_path / "missing"))


def test_preset_persists_in_settings(tmp_path):
    from core.storage import JsonStore

    store = JsonStore(str(tmp_path / "settings.json"), str(tmp_path / "history.json"))
    preset = build_preset("mp3", "128", True, False, str(tmp_path))
    assert store.save_settings({"presets": {"Phone": preset}})
    assert store.load_settings({})["presets"]["Phone"] == preset
