"""Validate release tags against the version declared in pyproject.toml."""

import re
import sys
import tomllib
from pathlib import Path


def validate_release_tag(tag: str, project_version: str) -> str:
    """Return the version if the stable SemVer tag matches the project."""
    if not re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag):
        raise ValueError("Release tag must use stable SemVer, for example v2.1.0")
    version = tag[1:]
    if version != project_version:
        raise ValueError(f"Release tag {tag} does not match project version {project_version}")
    return version


def main() -> int:
    if len(sys.argv) != 2:
        sys.stderr.write("Usage: python -m utils.release_version TAG\n")
        return 2
    with Path("pyproject.toml").open("rb") as project_file:
        project_version = tomllib.load(project_file)["project"]["version"]
    try:
        validate_release_tag(sys.argv[1], project_version)
    except ValueError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
