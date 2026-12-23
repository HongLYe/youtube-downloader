"""Offline checks for release update decisions."""

from core.updates import latest_stable_version, should_check_for_updates


def test_only_newer_stable_versions_are_reported():
    assert latest_stable_version("2.1.0", "v2.2.0") == "2.2.0"
    assert latest_stable_version("2.1.0", "v2.1.0") is None
    assert latest_stable_version("2.1.0", "v2.0.9") is None
    assert latest_stable_version("2.1.0", "v3.0.0-rc.1") is None
    assert latest_stable_version("2.1.0", "v02.2.0") is None


def test_checks_respect_opt_out_and_daily_interval():
    assert not should_check_for_updates(False, None, 100000)
    assert should_check_for_updates(True, None, 100000)
    assert not should_check_for_updates(True, 50000, 100000)
    assert should_check_for_updates(True, 10000, 100000)
    assert should_check_for_updates(True, 200000, 100000)


def test_fetch_latest_release_handles_github_and_offline(monkeypatch):
    import io
    from urllib.error import URLError

    from core import updates

    monkeypatch.setattr(updates, "urlopen", lambda *args, **kwargs: io.BytesIO(b'{"tag_name":"v2.2.0"}'))
    assert updates.fetch_latest_tag() == "v2.2.0"

    def offline(*args, **kwargs):
        raise URLError("offline")

    monkeypatch.setattr(updates, "urlopen", offline)
    assert updates.fetch_latest_tag() is None


def test_current_version_is_available_from_project_metadata():
    from core.updates import current_version

    assert len(current_version().split(".")) == 3
