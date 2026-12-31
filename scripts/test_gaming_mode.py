#!/usr/bin/env python3
"""Tests for Gaming Mode Steam detection, shim, wrapper and greeter default."""

from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYNC = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/steam-presence-sync"
WRAPPER = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/gaming-mode"
GREETER_DEFAULT = (
    ROOT / "files/gregos-overlay/root/usr/libexec/gregos/greeter-default-session"
)
HIDDEN_DESKTOP = """\
[Desktop Entry]
Encoding=UTF-8
Name=Gaming Mode
Comment=Steam Gaming Mode session
Exec=gamescope-session-plus steam
TryExec=/usr/bin/gamescope
Hidden=true
Type=Application
DesktopNames=gamescope
"""


class SteamPresenceSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.hidden = self.root / "usr/share/wayland-sessions/gamescope-session-steam.desktop"
        self.hidden.parent.mkdir(parents=True)
        self.hidden.write_text(HIDDEN_DESKTOP, encoding="utf-8")
        self.home = self.root / "home"
        self.home.mkdir()
        self.visible = (
            self.root
            / "usr/local/share/wayland-sessions/gamescope-session-steam.desktop"
        )
        self.shim = self.root / "usr/local/bin/steam"

    def run_sync(self) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "GREGOS_STEAM_PRESENCE_ROOT": str(self.root),
        }
        return subprocess.run(
            ["bash", str(SYNC)], env=env, capture_output=True, text=True, timeout=20
        )

    def write_exec(self, path: Path, body: str = "#!/bin/sh\n") -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)

    def test_no_steam_keeps_session_hidden_and_no_shim(self) -> None:
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.visible.exists())
        self.assertFalse(self.shim.exists())

    def test_nix_steam_enables_session_with_wrapper(self) -> None:
        steam = self.home / "alice/.nix-profile/bin/steam"
        self.write_exec(steam)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            "Exec=/usr/libexec/gregos/gaming-mode",
            self.visible.read_text(encoding="utf-8"),
        )
        self.assertNotIn("Hidden=", self.visible.read_text(encoding="utf-8"))
        self.assertFalse(self.shim.exists())

        steam.unlink()
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.visible.exists())

    def test_system_flatpak_steam_installs_and_removes_shim(self) -> None:
        active = self.root / "var/lib/flatpak/app/com.valve.Steam/current/active"
        active.mkdir(parents=True)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.visible.exists())
        self.assertTrue(self.shim.exists())
        self.assertTrue(self.shim.stat().st_mode & stat.S_IXUSR)
        text = self.shim.read_text(encoding="utf-8")
        self.assertIn("/usr/bin/flatpak run com.valve.Steam", text)

        active.rmdir()
        active.parent.rmdir()
        active.parent.parent.rmdir()
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.shim.exists())
        self.assertFalse(self.visible.exists())

    def test_user_flatpak_exports_entry_enables_session_and_shim(self) -> None:
        export = self.home / "bob/.local/share/flatpak/exports/bin/com.valve.Steam"
        export.parent.mkdir(parents=True)
        export.write_text("", encoding="utf-8")
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.visible.exists())
        self.assertTrue(self.shim.exists())

    def test_snap_steam_needs_no_shim(self) -> None:
        snap = self.root / "var/lib/snapd/snap/bin/steam"
        self.write_exec(snap)
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.visible.exists())
        self.assertFalse(self.shim.exists())

    def test_non_gaming_image_does_nothing(self) -> None:
        self.hidden.unlink()
        self.write_exec(self.home / "alice/.nix-profile/bin/steam")
        result = self.run_sync()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.visible.exists())
        self.assertFalse(self.shim.exists())


class GamingModeWrapperTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "log"
        for name in ("gamescope-session-plus", "start-umbriel", "systemctl", "flatpak"):
            path = self.bin / name
            path.write_text(
                "#!/usr/bin/bash\n"
                f'printf "%s %s\\n" "{name}" "$*" >> "{self.log}"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            path.chmod(0o755)

    def run_wrapper(self, home: Path) -> subprocess.CompletedProcess[str]:
        env = {
            "HOME": str(home),
            "USER": "alice",
            "PATH": f"{self.bin}:/usr/bin:/bin",
        }
        return subprocess.run(
            ["bash", str(WRAPPER)],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_starts_gaming_mode_with_nix_steam(self) -> None:
        home = self.root / "home"
        steam = home / ".nix-profile/bin/steam"
        steam.parent.mkdir(parents=True)
        steam.write_text("#!/bin/sh\n", encoding="utf-8")
        steam.chmod(0o755)
        result = self.run_wrapper(home)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.log.read_text(encoding="utf-8").splitlines()
        self.assertIn("gamescope-session-plus steam", calls)
        self.assertTrue(any(line.startswith("systemctl --user set-environment PATH=") for line in calls))

    def test_falls_back_to_umbriel_without_steam(self) -> None:
        home = self.root / "empty-home"
        home.mkdir()
        result = self.run_wrapper(home)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.log.read_text(encoding="utf-8").splitlines()
        self.assertTrue(any(line.startswith("start-umbriel") for line in calls))
        self.assertNotIn("gamescope-session-plus steam", calls)


class GreeterDefaultSessionTests(unittest.TestCase):
    def run_default(self, content: str) -> str:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "greeter.toml"
            path.write_text(content, encoding="utf-8")
            result = subprocess.run(
                ["/usr/bin/python3", str(GREETER_DEFAULT), str(path)],
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return path.read_text(encoding="utf-8")

    def test_appends_session_default_when_missing(self) -> None:
        updated = self.run_default("# greeter\n[appearance]\nscheme = \"Noctalia\"\n")
        self.assertEqual(tomllib.loads(updated)["session"]["default"], "Umbriel")

    def test_inserts_into_existing_empty_session_table(self) -> None:
        updated = self.run_default("[session]\n# default is unset\n[user]\ndefault = \"alice\"\n")
        data = tomllib.loads(updated)
        self.assertEqual(data["session"]["default"], "Umbriel")
        self.assertEqual(data["user"]["default"], "alice")

    def test_keeps_admin_default(self) -> None:
        original = '[session]\ndefault = "Gaming Mode"\n'
        updated = self.run_default(original)
        self.assertEqual(updated, original)


if __name__ == "__main__":
    unittest.main()
