#!/usr/bin/env python3
"""Regression coverage for SMB/CIFS fstab mount support."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SambaMountSupportTests(unittest.TestCase):
    def test_image_ships_cifs_utils_and_talloc(self) -> None:
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("bluefin/cifs-utils.bst", deps)
        cifs = (ROOT / "elements/bluefin/cifs-utils.bst").read_text()
        self.assertIn("project-id: 287", cifs)
        self.assertIn("version: 7.9", cifs)
        self.assertIn("bluefin/talloc.bst", cifs)
        # mount.cifs must be in /usr/bin and cifs.upcall needs its request-key rule.
        self.assertIn("--sbindir=%{bindir}", cifs)
        self.assertIn('ROOTSBINDIR: "%{bindir}"', cifs)
        self.assertIn("contrib/request-key.d/cifs.spnego.conf", cifs)
        talloc = (ROOT / "elements/bluefin/talloc.bst").read_text()
        self.assertIn("project-id: 1733", talloc)
        self.assertIn("version: 2.6.0", talloc)

    def test_run_media_automounts_do_not_fail_permanently(self) -> None:
        dropin = ROOT / (
            "files/gregos-overlay/root/usr/lib/systemd/system/"
            "run-media-.mount.d/10-gregos-automount-retry.conf"
        )
        text = dropin.read_text()
        self.assertIn("[Unit]", text)
        self.assertIn("StartLimitIntervalSec=0", text)


if __name__ == "__main__":
    unittest.main()
