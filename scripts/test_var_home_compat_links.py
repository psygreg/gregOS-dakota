#!/usr/bin/env python3
"""Tests for files/var-home-compat-links/bluefin-var-home-compat-links."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/var-home-compat-links/bluefin-var-home-compat-links"

# Fake stat for exercising the bind-layout skip: both stat calls report the
# same device:inode, as /home and /var/home do when bind-mounted together.
FAKE_STAT = """#!/usr/bin/env python3
print("1:1")
"""


class VarHomeCompatLinksTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.home = self.root / "home"
        self.var_home = self.root / "var/home"
        self.home.mkdir()
        self.var_home.mkdir(parents=True)

    def run_script(self, *, same_layout: bool = False) -> subprocess.CompletedProcess:
        env = {**os.environ, "VAR_HOME_COMPAT_ROOT": str(self.root)}
        if same_layout:
            fakebin = self.root / "bin"
            fakebin.mkdir()
            stat = fakebin / "stat"
            stat.write_text(FAKE_STAT)
            stat.chmod(0o755)
            env["PATH"] = f"{fakebin}:{os.environ['PATH']}"
        return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)

    def test_mirrors_each_top_level_home_entry(self) -> None:
        (self.home / "alice").mkdir()
        (self.home / "nix").mkdir()
        res = self.run_script()
        self.assertEqual(res.returncode, 0, res.stderr)
        for name in ("alice", "nix"):
            link = self.var_home / name
            self.assertTrue(link.is_symlink(), name)
            self.assertEqual(os.readlink(link), str(self.home / name))
            self.assertTrue(link.is_dir())

    def test_leaves_existing_var_home_entries_alone(self) -> None:
        (self.home / "alice").mkdir()
        existing = self.var_home / "alice"
        existing.mkdir()
        marker = existing / "marker"
        marker.write_text("keep")
        res = self.run_script()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(existing.is_symlink())
        self.assertTrue(marker.is_file())

    def test_skips_bind_layout_with_same_directory_identity(self) -> None:
        (self.home / "alice").mkdir()
        res = self.run_script(same_layout=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.var_home / "alice").exists())
        self.assertFalse((self.var_home / "alice").is_symlink())

    def test_skips_when_var_home_is_already_a_symlink(self) -> None:
        (self.home / "alice").mkdir()
        target = self.root / "elsewhere"
        target.mkdir()
        self.var_home.rmdir()
        self.var_home.symlink_to(target)
        res = self.run_script()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(list(target.iterdir()), [])

    def test_skips_lost_and_found(self) -> None:
        (self.home / "lost+found").mkdir()
        res = self.run_script()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.var_home / "lost+found").exists())
        self.assertFalse((self.var_home / "lost+found").is_symlink())

    def test_is_idempotent(self) -> None:
        (self.home / "alice").mkdir()
        first = self.run_script()
        self.assertEqual(first.returncode, 0, first.stderr)
        link = self.var_home / "alice"
        target = os.readlink(link)
        second = self.run_script()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(os.readlink(link), target)
        self.assertEqual(list(self.var_home.iterdir()), [link])

    def test_noop_when_home_missing(self) -> None:
        self.home.rmdir()
        res = self.run_script()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(list(self.var_home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
