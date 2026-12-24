"""Release tags must identify the version packaged by the project."""

import pytest

from utils.release_version import validate_release_tag


def test_release_tag_matches_project_version():
    assert validate_release_tag("v2.1.0", "2.1.0") == "2.1.0"


@pytest.mark.parametrize("tag", ["2.1.0", "v2.1", "v02.1.0", "v2.1.0-rc.1", "v2.1.0+build"])
def test_release_tag_requires_stable_semver(tag):
    with pytest.raises(ValueError):
        validate_release_tag(tag, "2.1.0")


def test_release_tag_must_match_project_version():
    with pytest.raises(ValueError):
        validate_release_tag("v2.1.1", "2.1.0")
