#!/usr/bin/env python3
"""Tests for the fork image invariant guard."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
import sys

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "scripts"))
import check_image_invariants as invariants  # noqa: E402


class ImageInvariantTests(unittest.TestCase):
    def test_current_repository_is_intact(self):
        self.assertEqual(invariants.check_image_invariants(REPOSITORY), [])

    def test_missing_required_customization_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            errors = invariants.check_image_invariants(root)
        self.assertTrue(any("required fork path is missing" in error for error in errors))
        self.assertTrue(any("required fork file is missing" in error for error in errors))

    def test_removed_ghostty_element_is_reported_when_reintroduced(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ghostty = root / "elements/bluefin/ghostty.bst"
            ghostty.parent.mkdir(parents=True)
            ghostty.write_text("kind: manual\n")
            errors = invariants.check_image_invariants(root)
        self.assertTrue(any("ghostty.bst" in error and "present again" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
