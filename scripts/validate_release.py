
"""Validate a stable HireFlow AI release version."""

import argparse
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

VERSION_FILE = ROOT / "VERSION"

CHANGELOG_FILE = ROOT / "CHANGELOG.md"

VERSION_PATTERN = re.compile(
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)"
)


def validate_release(tag, version, changelog):

    if not VERSION_PATTERN.fullmatch(version):

        raise ValueError(
            "VERSION must contain a stable semantic version"
        )

    expected_tag = f"v{version}"

    if tag != expected_tag:

        raise ValueError(
            "Git tag does not match the VERSION file"
        )

    heading_pattern = re.compile(
        rf"^## \[{re.escape(version)}\](?:\s|$)",
        re.MULTILINE,
    )

    if not heading_pattern.search(changelog):

        raise ValueError(
            "Release version is missing from CHANGELOG.md"
        )

    return version


def main():

    parser = argparse.ArgumentParser(
        description="Validate HireFlow AI release metadata"
    )

    parser.add_argument(
        "--tag",
        required=True,
        help="Git release tag, for example v1.0.0",
    )

    args = parser.parse_args()

    try:

        version = VERSION_FILE.read_text(
            encoding="utf-8"
        ).strip()

        changelog = CHANGELOG_FILE.read_text(
            encoding="utf-8"
        )

        validated_version = validate_release(
            args.tag,
            version,
            changelog,
        )

    except (ValueError, OSError) as error:

        print(
            f"RELEASE VALIDATION FAILED: {error}",
            file=sys.stderr,
        )

        return 1

    print(f"Release version: {validated_version}")

    print(f"Git tag: {args.tag}")

    print("Changelog entry: PRESENT")

    print("ALL RELEASE VALIDATION CHECKS PASSED")

    return 0


if __name__ == "__main__":
    sys.exit(main())
