#!/usr/bin/env python3
"""Tests for the BLS boot menu title reconciliation helper."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/harpy-overlay/root/usr/libexec/harpy/bls-title-sync"


class BlsTitleSyncTests(unittest.TestCase):
    def run_sync(self, root: Path) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ, HARPY_BLS_TITLE_PREFIX=str(root))
        return subprocess.run([str(SCRIPT)], env=env, text=True, capture_output=True)

    def make_tree(self, root: Path, entries: dict[str, str]) -> None:
        entries_dir = root / "boot/loader/entries"
        entries_dir.mkdir(parents=True)
        for name, content in entries.items():
            (entries_dir / name).write_text(content, encoding="utf-8")

    def add_deployment(self, root: Path, digest: str, pretty_name: str) -> None:
        deployment = root / f"ostree/deploy/default/deploy/{digest}.0"
        (deployment / "usr/lib").mkdir(parents=True)
        (deployment / "usr/lib/os-release").write_text(
            f'NAME="{pretty_name}"\nPRETTY_NAME="{pretty_name}"\nID=test\n',
            encoding="utf-8",
        )
        link = root / f"ostree/boot.1/default/hash/{digest}"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(f"../../../deploy/default/deploy/{digest}.0")

    def test_updates_name_per_deployment_and_keeps_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                {
                    "ostree-1.conf": (
                        "title gregOS Dakota (ostree:1)\n"
                        "version 1\n"
                        "options ostree=/ostree/boot.1/default/hash/old rd.luks.uuid=x root=UUID=1\n"
                        "linux /ostree/default-old/vmlinuz\n"
                    ),
                    "ostree-2.conf": (
                        "title gregOS Dakota (ostree:0)\n"
                        "version 2\n"
                        "options ostree=/ostree/boot.1/default/hash/new\n"
                        "linux /ostree/default-new/vmlinuz\n"
                    ),
                },
            )
            self.add_deployment(root, "new", "Harpy")
            self.add_deployment(root, "old", "gregOS Dakota")

            result = self.run_sync(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            first = (root / "boot/loader/entries/ostree-1.conf").read_text(encoding="utf-8")
            second = (root / "boot/loader/entries/ostree-2.conf").read_text(encoding="utf-8")
            self.assertIn("title gregOS Dakota (ostree:1)\n", first)
            self.assertIn("title Harpy (ostree:0)\n", second)
            self.assertIn("options ostree=/ostree/boot.1/default/hash/new\n", second)

            # Idempotent: a second run leaves the entries byte-for-byte identical.
            again = self.run_sync(root)
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertEqual(
                (root / "boot/loader/entries/ostree-2.conf").read_text(encoding="utf-8"),
                second,
            )

    def test_keeps_single_osname_and_other_title_text(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                {
                    "ostree-1.conf": (
                        "title Old Name (ostree:default:0)\n"
                        "options ostree=/ostree/boot.1/default/hash/new\n"
                    ),
                },
            )
            self.add_deployment(root, "new", "Harpy")
            result = self.run_sync(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            text = (root / "boot/loader/entries/ostree-1.conf").read_text(encoding="utf-8")
            self.assertIn("title Harpy (ostree:default:0)\n", text)

    def test_skips_entry_when_deployment_os_release_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            entry = root / "boot/loader/entries/ostree-0.conf"
            self.make_tree(
                root,
                {entry.name: "title Old (ostree:0)\noptions ostree=/ostree/boot.1/default/hash/missing\n"},
            )
            result = self.run_sync(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                entry.read_text(encoding="utf-8"),
                "title Old (ostree:0)\noptions ostree=/ostree/boot.1/default/hash/missing\n",
            )


if __name__ == "__main__":
    unittest.main()
