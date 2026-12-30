#!/usr/bin/env python3
"""Tests for the machine-local vconsole.keymap karg migration helper."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/vconsole-karg-migrate"


class VconsoleKargMigrateTests(unittest.TestCase):
    def run_migration(self, root: Path) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ, GREGOS_VSCONSOLE_MIGRATE_PREFIX=str(root))
        return subprocess.run([str(SCRIPT)], env=env, text=True, capture_output=True)

    def make_tree(self, root: Path, cmdline: str, vconsole: str, entries: dict[str, str]) -> None:
        (root / "proc").mkdir(parents=True)
        (root / "etc").mkdir()
        entries_dir = root / "boot/loader/entries"
        entries_dir.mkdir(parents=True)
        (root / "proc/cmdline").write_text(cmdline, encoding="utf-8")
        if vconsole is not None:
            (root / "etc/vconsole.conf").write_text(vconsole, encoding="utf-8")
        for name, content in entries.items():
            (entries_dir / name).write_text(content, encoding="utf-8")

    def test_moves_cmdline_keymap_into_vconsole_conf_and_bls(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                "ostree=/ostree/boot.0/default/hash/0 rd.luks.uuid=x root=UUID=1 "
                "vconsole.keymap=br rhgb quiet\n",
                'KEYMAP="br"\nFONT="eurlatgr"\n',
                {
                    "ostree-0.conf": (
                        "title gregOS Dakota (ostree:0)\n"
                        "version 2\n"
                        "options ostree=/ostree/boot.0/default/hash/0 "
                        "vconsole.keymap=br rhgb quiet\n"
                        "linux /ostree/default-hash/vmlinuz\n"
                    ),
                    "ostree-1.conf": (
                        "title Bazzite (ostree:1)\n"
                        "options ostree=/ostree/boot.0/default/old/0 "
                        "vconsole.keymap=br loglevel=3\n"
                    ),
                },
            )

            result = self.run_migration(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            vconsole = (root / "etc/vconsole.conf").read_text(encoding="utf-8")
            self.assertEqual(vconsole, 'KEYMAP="br"\nFONT="eurlatgr"\n')
            first = (root / "boot/loader/entries/ostree-0.conf").read_text(encoding="utf-8")
            self.assertNotIn("vconsole.keymap", first)
            self.assertIn("options ostree=/ostree/boot.0/default/hash/0 rhgb quiet\n", first)
            self.assertIn("title gregOS Dakota (ostree:0)\n", first)
            second = (root / "boot/loader/entries/ostree-1.conf").read_text(encoding="utf-8")
            self.assertIn("options ostree=/ostree/boot.0/default/old/0 loglevel=3\n", second)

    def test_writes_keymap_to_conf_when_missing_or_different(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                "root=UUID=1 vconsole.keymap=br\n",
                'FONT="eurlatgr"\n',
                {"ostree-0.conf": "options root=UUID=1 vconsole.keymap=br\n"},
            )
            result = self.run_migration(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            vconsole = (root / "etc/vconsole.conf").read_text(encoding="utf-8")
            self.assertEqual(vconsole, 'FONT="eurlatgr"\nKEYMAP="br"\n')

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                "root=UUID=1 vconsole.keymap=br\n",
                'KEYMAP="us"\nFONT="eurlatgr"\n',
                {"ostree-0.conf": "options root=UUID=1 vconsole.keymap=br\n"},
            )
            result = self.run_migration(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            vconsole = (root / "etc/vconsole.conf").read_text(encoding="utf-8")
            self.assertEqual(vconsole, 'KEYMAP="br"\nFONT="eurlatgr"\n')

    def test_noop_without_cmdline_keymap(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                "root=UUID=1 rhgb quiet\n",
                'KEYMAP="br"\n',
                {"ostree-0.conf": "options root=UUID=1 vconsole.keymap=br\n"},
            )
            before = (root / "boot/loader/entries/ostree-0.conf").read_text(encoding="utf-8")
            result = self.run_migration(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")
            after = (root / "boot/loader/entries/ostree-0.conf").read_text(encoding="utf-8")
            self.assertEqual(after, before)

    def test_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(
                root,
                "root=UUID=1 vconsole.keymap=br\n",
                'KEYMAP="br"\n',
                {"ostree-0.conf": "options root=UUID=1 vconsole.keymap=br quiet\n"},
            )
            first = self.run_migration(root)
            self.assertEqual(first.returncode, 0, first.stderr)
            after_first = (root / "boot/loader/entries/ostree-0.conf").read_text(encoding="utf-8")
            self.assertEqual(after_first, "options root=UUID=1 quiet\n")
            second = self.run_migration(root)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual((root / "boot/loader/entries/ostree-0.conf").read_text(encoding="utf-8"), after_first)


if __name__ == "__main__":
    unittest.main()
