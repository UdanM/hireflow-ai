
"""Unit tests for stable release version validation."""

import unittest

from scripts.validate_release import validate_release


class ReleaseValidationTests(unittest.TestCase):

    def setUp(self):

        self.version = "1.0.0"

        self.tag = "v1.0.0"

        self.changelog = (
            "# Changelog\n\n"
            "## [1.0.0] - Initial release\n"
        )

    def test_valid_release(self):

        result = validate_release(
            self.tag,
            self.version,
            self.changelog,
        )

        self.assertEqual(result, "1.0.0")

    def test_mismatched_tag(self):

        with self.assertRaisesRegex(
            ValueError,
            "Git tag does not match",
        ):

            validate_release(
                "v2.0.0",
                self.version,
                self.changelog,
            )

    def test_missing_tag_prefix(self):

        with self.assertRaisesRegex(
            ValueError,
            "Git tag does not match",
        ):

            validate_release(
                "1.0.0",
                self.version,
                self.changelog,
            )

    def test_invalid_version(self):

        with self.assertRaisesRegex(
            ValueError,
            "stable semantic version",
        ):

            validate_release(
                "v1.0",
                "1.0",
                self.changelog,
            )

    def test_leading_zero_in_version(self):

        with self.assertRaisesRegex(
            ValueError,
            "stable semantic version",
        ):

            validate_release(
                "v01.0.0",
                "01.0.0",
                self.changelog,
            )

    def test_unsupported_prerelease(self):

        with self.assertRaisesRegex(
            ValueError,
            "stable semantic version",
        ):

            validate_release(
                "v1.0.0-beta.1",
                "1.0.0-beta.1",
                self.changelog,
            )

    def test_missing_changelog_entry(self):

        with self.assertRaisesRegex(
            ValueError,
            "missing from CHANGELOG",
        ):

            validate_release(
                self.tag,
                self.version,
                "# Changelog\n",
            )


if __name__ == "__main__":
    unittest.main()
