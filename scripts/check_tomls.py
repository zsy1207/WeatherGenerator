#!/usr/bin/env -S uv run

"""Check that selected package metadata matches the root pyproject.toml."""

import tomllib
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_CHECKED_FIELDS = (("build-system",), ("project", "requires-python"))


def read_checked_fields(path):
    """Load the required fields, identifying the source of any missing key."""
    with path.open("rb") as toml_file:
        metadata = tomllib.load(toml_file)

    fields = {}
    for keys in _CHECKED_FIELDS:
        name = ".".join(keys)
        value = metadata
        for key in keys:
            if not isinstance(value, dict) or key not in value:
                raise ValueError(f"{path}: missing {name}")
            value = value[key]
        fields[name] = value
    return fields


def check_tomls(main_toml, *tomls):
    """Raise an error when any package uses different metadata."""
    expected = read_checked_fields(main_toml)
    mismatches = []
    for path in tomls:
        for name, value in read_checked_fields(path).items():
            if value != expected[name]:
                mismatches.append(
                    f"{path}: {name} is {value!r}, expected {expected[name]!r} from {main_toml}"
                )
    if mismatches:
        raise ValueError("\n".join(mismatches))


if __name__ == "__main__":
    main_toml = _REPO_ROOT / "pyproject.toml"
    sub_packages = ["evaluate", "common", "metrics", "readers_extra"]
    tomls = [_REPO_ROOT / "packages" / package / "pyproject.toml" for package in sub_packages]
    try:
        check_tomls(main_toml, *tomls)
    except ValueError as error:
        raise SystemExit(str(error)) from error
