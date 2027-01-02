#!/usr/bin/env python3
"""Regression coverage for KDE Connect and the bundled Phone Connect plugin."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "files/harpy-overlay/root"
PLUGIN = OVERLAY / "usr/share/harpy/noctalia-plugins/phone-connect"
NOCTALIA_DEFAULT = (
    OVERLAY / "usr/share/harpy/dotfiles/noctalia/16-harpy-phone-connect.toml"
)
SEED = OVERLAY / "usr/libexec/harpy/umbriel-config-seed"
PAYLOAD = ROOT / "scripts/payload-inner.sh"
SETUP = OVERLAY / "usr/share/harpy/setup-image.sh"


class PhoneConnectPluginTests(unittest.TestCase):
    def test_manifest_points_at_shipped_runtime_files(self) -> None:
        manifest = tomllib.loads((PLUGIN / "plugin.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "icefish/phone-connect")
        for dependency in ("kdeconnect", "gdbus", "python3", "PyGObject", "sshfs"):
            self.assertIn(dependency, manifest["dependencies"])
        entries = []
        for kind in ("service", "widget", "shortcut", "panel"):
            entries.extend(entry["entry"] for entry in manifest.get(kind, []))
        self.assertTrue(entries)
        for entry in entries:
            self.assertTrue((PLUGIN / entry).is_file(), entry)
        self.assertTrue((PLUGIN / "bridge.py").is_file())
        for module in (
            "connection-service.luau",
            "media-view.luau",
            "messaging-model.luau",
            "messaging-service.luau",
        ):
            self.assertTrue((PLUGIN / module).is_file(), module)
        self.assertTrue(any((PLUGIN / "translations").glob("*.json")))

    def test_noctalia_default_enables_phone_connect(self) -> None:
        config = tomllib.loads(NOCTALIA_DEFAULT.read_text(encoding="utf-8"))
        self.assertIn("icefish/phone-connect", config["plugins"]["enabled"])
        shell_defaults = tomllib.loads(
            (NOCTALIA_DEFAULT.parent / "11-harpy-shell-defaults.toml").read_text(
                encoding="utf-8"
            )
        )
        end = shell_defaults["bar"]["default"]["end"]
        self.assertEqual(end.index("bar"), end.index("clipboard") + 1)
        self.assertEqual(end.index("network"), end.index("bar") + 1)
        self.assertEqual(
            shell_defaults["widget"]["bar"]["type"],
            "icefish/phone-connect:bar",
        )

    def test_seed_links_plugin_into_existing_and_fresh_homes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "home" / Path.home().name
            home.mkdir(parents=True)
            sources = root / "src"
            umbriel = sources / "umbriel"
            noctalia = sources / "noctalia"
            plugins = sources / "noctalia-plugins"
            for directory in (umbriel / "defaults", noctalia, plugins / "phone-connect"):
                directory.mkdir(parents=True)
            (umbriel / "defaults/config.toml").write_text(
                '[include]\nfiles = ["/etc/xdg/umbriel/config.toml"]\n', encoding="utf-8"
            )
            (umbriel / "noctalia.toml").write_text("[general]\n", encoding="utf-8")
            (noctalia / "10-harpy-defaults.toml").write_text("[shell]\n", encoding="utf-8")
            for name in (
                "11-harpy-shell-defaults.toml",
                "12-harpy-fingerprint.toml",
                "15-harpy-session-actions.toml",
            ):
                (noctalia / name).write_text("[bar.default]\n", encoding="utf-8")
            (noctalia / "16-harpy-phone-connect.toml").write_text(
                '[plugins]\nenabled = [ "icefish/phone-connect" ]\n', encoding="utf-8"
            )
            (plugins / "phone-connect/plugin.toml").write_text(
                'id = "icefish/phone-connect"\n', encoding="utf-8"
            )
            # An existing local plugin must be preserved instead of overwritten.
            env = {
                **os.environ,
                "HARPY_HOME_ROOT": str(root / "home"),
                "HARPY_UMBRIEL_SRC": str(umbriel),
                "HARPY_NOCTALIA_SRC": str(noctalia),
                "HARPY_NOCTALIA_PLUGINS_SRC": str(plugins),
            }
            result = subprocess.run(
                [str(SEED)], env=env, text=True, capture_output=True, timeout=20
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(
                (home / ".config/noctalia/16-harpy-phone-connect.toml").is_file()
            )
            link = home / ".local/share/noctalia/plugins/phone-connect"
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), (plugins / "phone-connect").resolve())
            output = (home / ".local/share/noctalia/plugins/phone-connect/plugin.toml")
            self.assertEqual(
                output.read_text(encoding="utf-8"), 'id = "icefish/phone-connect"\n'
            )

            # A user-owned local plugin is left untouched on later seeds.
            link.unlink()
            link.mkdir()
            (link / "plugin.toml").write_text('id = "user/phone-connect"\n', encoding="utf-8")
            second = subprocess.run(
                [str(SEED)], env=env, text=True, capture_output=True, timeout=20
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(
                (link / "plugin.toml").read_text(encoding="utf-8"),
                'id = "user/phone-connect"\n',
            )

    def test_seed_upgrades_only_stock_bar_layout(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "home" / Path.home().name
            home.mkdir(parents=True)
            sources = root / "src"
            umbriel = sources / "umbriel"
            noctalia = sources / "noctalia"
            plugins = sources / "noctalia-plugins"
            for directory in (umbriel / "defaults", noctalia, plugins / "phone-connect"):
                directory.mkdir(parents=True)
            (umbriel / "defaults/config.toml").write_text("[include]\n", encoding="utf-8")
            (umbriel / "noctalia.toml").write_text("[general]\n", encoding="utf-8")
            (noctalia / "10-harpy-defaults.toml").write_text("[shell]\n", encoding="utf-8")
            for name in (
                "12-harpy-fingerprint.toml",
                "15-harpy-session-actions.toml",
                "16-harpy-phone-connect.toml",
            ):
                (noctalia / name).write_text("[bar.default]\n", encoding="utf-8")
            (noctalia / "11-harpy-shell-defaults.toml").write_text(
                (NOCTALIA_DEFAULT.parent / "11-harpy-shell-defaults.toml").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )
            (plugins / "phone-connect/plugin.toml").write_text(
                'id = "icefish/phone-connect"\n', encoding="utf-8"
            )
            env = {
                **os.environ,
                "HARPY_HOME_ROOT": str(root / "home"),
                "HARPY_UMBRIEL_SRC": str(umbriel),
                "HARPY_NOCTALIA_SRC": str(noctalia),
                "HARPY_NOCTALIA_PLUGINS_SRC": str(plugins),
            }
            bar_default = home / ".config/noctalia/11-harpy-shell-defaults.toml"
            bar_default.parent.mkdir(parents=True)
            stock = (
                '[bar.default]\n'
                'end = [ "tray", "notifications", "clipboard", "network", '
                '"bluetooth", "volume", "brightness", "battery", '
                '"control-center", "session" ]\n'
            )
            bar_default.write_text(stock, encoding="utf-8")
            result = subprocess.run(
                [str(SEED)], env=env, text=True, capture_output=True, timeout=20
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            migrated = bar_default.read_text(encoding="utf-8")
            self.assertIn('"clipboard", "bar", "network"', migrated)
            self.assertIn('[widget.bar]\ntype = "icefish/phone-connect:bar"', migrated)

            custom = '[bar.default]\nend = [ "tray", "clock", "network" ]\n'
            bar_default.write_text(custom, encoding="utf-8")
            result = subprocess.run(
                [str(SEED)], env=env, text=True, capture_output=True, timeout=20
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(bar_default.read_text(encoding="utf-8"), custom)

    def test_payload_packages_kde_connect_and_keeps_desktop_trim(self) -> None:
        payload = PAYLOAD.read_text(encoding="utf-8")
        for package in (
            "kde-connect",
            "kde-connect-libs",
            "kde-connect-nautilus",
            "kdeconnectd",
            "fuse-sshfs",
        ):
            self.assertIn(package, payload)
        self.assertIn("kdeconnect-share.py", payload)
        self.assertIn("/usr/lib64/qt6", payload)
        setup = SETUP.read_text(encoding="utf-8")
        self.assertIn("noctalia-plugins", setup)
        self.assertIn("kdeconnectd", setup)
        self.assertIn("kdeconnect-share.py", setup)
        self.assertIn("libQt6*", setup)


if __name__ == "__main__":
    unittest.main()
