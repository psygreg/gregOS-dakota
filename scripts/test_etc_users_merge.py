#!/usr/bin/env python3
"""Tests for the bootc /etc service-account merge helper."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/etc-users-merge"


class EtcUsersMergeTests(unittest.TestCase):
    def run_merge(self, prefix: Path) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ, GREGOS_ETC_USERS_MERGE_PREFIX=str(prefix))
        return subprocess.run([str(SCRIPT)], env=env, text=True, capture_output=True)

    def test_appends_missing_entries_and_preserves_local_data(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "etc").mkdir()
            (root / "usr/etc").mkdir(parents=True)
            (root / "etc/passwd").write_text(
                "root:x:0:0::/root:/bin/bash\n"
                "psygreg:x:1000:1000::/home/psygreg:/bin/bash",
                encoding="utf-8",
            )
            (root / "usr/etc/passwd").write_text(
                "root:x:0:0::/root:/bin/bash\n"
                "systemd-resolve:x:990:989::/:/sbin/nologin\n"
                "greeter:x:957:957::/var/lib/gregos-greeter:/bin/bash\n",
                encoding="utf-8",
            )
            (root / "etc/group").write_text(
                "root:x:0:\nwheel:x:10:psygreg\n",
                encoding="utf-8",
            )
            (root / "usr/etc/group").write_text(
                "root:x:0:\nwheel:x:10:\nvideo:x:982:greeter\n",
                encoding="utf-8",
            )
            (root / "etc/shadow").write_text(
                "root:!:19000:0:99999:7:::\n", encoding="utf-8"
            )
            (root / "usr/etc/shadow").write_text(
                "root:!:19000:0:99999:7:::\nsystemd-resolve:!*:19000::::::\n",
                encoding="utf-8",
            )

            first = self.run_merge(root)
            self.assertEqual(first.returncode, 0, first.stderr)
            passwd = (root / "etc/passwd").read_text(encoding="utf-8")
            self.assertIn("psygreg:x:1000:1000::/home/psygreg:/bin/bash", passwd)
            self.assertIn("systemd-resolve:x:990:989::/:/sbin/nologin", passwd)
            self.assertIn("greeter:x:957:957::/var/lib/gregos-greeter:/bin/bash", passwd)
            self.assertEqual(passwd.count("root:x:0:0::/root:/bin/bash"), 1)
            group = (root / "etc/group").read_text(encoding="utf-8")
            self.assertIn("wheel:x:10:psygreg", group)
            self.assertIn("video:x:982:greeter", group)
            self.assertEqual(group.count("root:x:0:\n"), 1)

            second = self.run_merge(root)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(second.stdout, "")
            self.assertEqual((root / "etc/passwd").read_text(encoding="utf-8"), passwd)

    def test_does_not_fail_when_image_databases_are_absent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "etc").mkdir()
            (root / "etc/passwd").write_text("root:x:0:0::/root:/bin/bash\n", encoding="utf-8")
            result = self.run_merge(root)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
