"""Tests for package versioning via setuptools_scm."""

import re
import subprocess
from importlib.metadata import version

import fastapi_mcp


# PEP 440 version pattern
PEP440_PATTERN = re.compile(
    r"^(\d+!)?"  # epoch
    r"\d+\.\d+\.\d+"  # major.minor.patch
    r"(\.dev\d+)?"  # dev release
    r"(\+.+)?$"  # local segment
)

# The tag_regex from pyproject.toml requires the v prefix.
# Tags matching this pattern are the only ones setuptools_scm will use.
TAG_REGEX = re.compile(r"^v(?P<version>\d+\.\d+\.\d+)$")


def test_version_attribute_exists():
    """The package exposes a __version__ attribute."""
    assert hasattr(fastapi_mcp, "__version__")


def test_version_is_string():
    """__version__ is a non-empty string."""
    assert isinstance(fastapi_mcp.__version__, str)
    assert len(fastapi_mcp.__version__) > 0


def test_version_is_pep440_compliant():
    """__version__ must conform to PEP 440."""
    assert PEP440_PATTERN.match(fastapi_mcp.__version__), (
        f"Version {fastapi_mcp.__version__!r} does not match PEP 440"
    )


def test_version_matches_metadata():
    """__version__ matches the version reported by importlib.metadata."""
    metadata_version = version("fastapi-mcp")
    assert fastapi_mcp.__version__ == metadata_version


def test_version_not_dev_fallback():
    """When installed properly, the version should not be the dev fallback."""
    assert fastapi_mcp.__version__ != "0.0.0.dev0"


def test_version_does_not_contain_v_prefix():
    """The resolved version must never contain the v prefix.

    setuptools_scm strips the v prefix from tags like v0.4.0 → 0.4.0.
    If the prefix leaks into __version__, the tag_regex or setuptools_scm
    configuration is broken.
    """
    assert not fastapi_mcp.__version__.startswith("v"), (
        f"Version {fastapi_mcp.__version__!r} still contains the 'v' prefix — "
        "setuptools_scm should strip it automatically"
    )


class TestTagRegex:
    """Verify the tag_regex pattern that enforces the v prefix requirement."""

    def test_valid_tags_match(self):
        """Tags with the v prefix and semver format must match."""
        valid_tags = ["v0.0.0", "v0.4.0", "v1.0.0", "v1.2.3", "v10.20.30"]
        for tag in valid_tags:
            assert TAG_REGEX.match(tag), f"Valid tag {tag!r} should match tag_regex"

    def test_tags_without_v_prefix_are_rejected(self):
        """Tags missing the v prefix must NOT match.

        This is the most common tagging mistake. Without the v prefix,
        setuptools_scm silently ignores the tag and falls back to a .dev version.
        """
        invalid_tags = ["0.4.0", "1.0.0", "1.2.3"]
        for tag in invalid_tags:
            assert not TAG_REGEX.match(tag), (
                f"Tag {tag!r} is missing the required 'v' prefix and must not match tag_regex"
            )

    def test_malformed_tags_are_rejected(self):
        """Tags that don't follow vMAJOR.MINOR.PATCH must not match."""
        invalid_tags = [
            "v1.0",         # missing patch
            "v1",           # only major
            "V1.0.0",       # uppercase V
            "ver1.0.0",     # wrong prefix
            "v1.0.0.0",     # extra segment
            "v1.0.0-rc1",   # pre-release suffix
            "v1.0.0beta",   # attached pre-release
            "release-1.0",  # non-semver prefix
        ]
        for tag in invalid_tags:
            assert not TAG_REGEX.match(tag), (
                f"Malformed tag {tag!r} should not match tag_regex"
            )

    def test_v_prefix_is_stripped_from_version(self):
        """The captured 'version' group must not include the v prefix."""
        match = TAG_REGEX.match("v1.2.3")
        assert match is not None
        assert match.group("version") == "1.2.3"


class TestGitTagConsistency:
    """Verify that existing Git tags in the repo follow the v prefix convention."""

    def test_all_version_tags_have_v_prefix(self):
        """Every version-like tag in the repo must start with v.

        Tags that look like version numbers but lack the v prefix will be
        silently ignored by setuptools_scm, leading to unexpected .dev versions.
        """
        result = subprocess.run(
            ["git", "tag", "-l"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return  # not in a git repo (e.g., installed from sdist)

        semver_like = re.compile(r"^\d+\.\d+\.\d+")
        for tag in result.stdout.strip().splitlines():
            tag = tag.strip()
            if not tag:
                continue
            assert not semver_like.match(tag), (
                f"Git tag {tag!r} looks like a version but is missing the required 'v' prefix. "
                f"Use 'v{tag}' instead."
            )
