#!/usr/bin/env python3
"""Tests for the Umbriel display-setup and clamshell IPC helpers."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISPLAY_SCRIPT = ROOT / "files/harpy-overlay/root/usr/libexec/harpy/umbriel-display-setup"
CLAMSHELL_SCRIPT = ROOT / "files/harpy-overlay/root/usr/libexec/harpy/clamshell"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_loader(
        name, importlib.machinery.SourceFileLoader(name, str(path))
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class UmbrielDisplaySetupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.display = load_module("harpy_umbriel_display_setup", DISPLAY_SCRIPT)
        cls.clamshell = load_module("harpy_umbriel_clamshell", CLAMSHELL_SCRIPT)

    def test_picks_highest_refresh_of_preferred_resolution(self) -> None:
        output = {
            "name": "DP-1",
            "enabled": True,
            "modes": [
                {"width": 2560, "height": 1440, "refresh_mhz": 60000, "preferred": False},
                {"width": 1920, "height": 1080, "refresh_mhz": 60000, "preferred": True},
                {"width": 1920, "height": 1080, "refresh_mhz": 143999, "preferred": False},
            ],
        }
        mode = self.display.native_best_mode(output)
        self.assertEqual(mode["refresh_mhz"], 143999)
        self.assertEqual(self.display.format_mode(mode), "1920x1080@143.999")
        self.assertEqual(
            self.display.output_modes([output]), {"DP-1": "1920x1080@143.999"}
        )

    def test_render_writes_output_sections_without_direct_scanout(self) -> None:
        content = self.display.render(
            {"DP-1": "2560x1440@144", "eDP-1": "1920x1200@60"},
            {"eDP-1"},
        )
        data = tomllib.loads(content)
        self.assertEqual(data["output"]["DP-1"]["mode"], "2560x1440@144")
        self.assertFalse(data["output"]["DP-1"]["direct_scanout"])
        self.assertNotIn("eDP-1", data["output"])

    def test_declared_outputs_follow_includes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "extra.toml").write_text(
                '[output."HDMI-A-1"]\nmode = "1920x1080@60"\n', encoding="utf-8"
            )
            (root / "config.toml").write_text(
                '[include.optional]\nfiles = ["extra.toml"]\n[output.DP-1]\nmode = "2560x1440@144"\n',
                encoding="utf-8",
            )
            declared = self.display.declared_outputs(root)
        self.assertIn("DP-1", declared)
        self.assertIn("HDMI-A-1", declared)

    def test_declared_outputs_ignores_generated_include(self) -> None:
        """The generated display file is active config, not a user override.

        Including it in declared_outputs made the watcher alternate between a
        config with and without the output section once per poll, which
        remodeset the external monitor every 5 seconds.
        """
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "config.toml").write_text(
                '[include.optional]\nfiles = ["harpy-display.toml"]\n',
                encoding="utf-8",
            )
            self.assertTrue(
                self.display.write_generated(
                    root, {"HDMI-A-1": "1920x1080@100"}
                )
            )
            declared = self.display.declared_outputs(root)
            self.assertNotIn("HDMI-A-1", declared)
            content = self.display.render(
                {"HDMI-A-1": "1920x1080@100"}, declared
            )
            self.assertIn('[output."HDMI-A-1"]', content)
            self.assertIn('mode = "1920x1080@100"', content)

    def test_clamshell_parses_umbriel_output_array(self) -> None:
        outputs = [
            {"name": "eDP-1", "enabled": True},
            {"name": "HDMI-A-1", "enabled": True},
            {"name": "DP-2", "enabled": False},
        ]
        self.assertEqual(
            self.clamshell.internal_output_names(outputs), ["eDP-1"]
        )
        self.assertEqual(
            self.clamshell.external_outputs_active(outputs), ["HDMI-A-1"]
        )
        self.assertTrue(self.clamshell.output_is_active(outputs[0]))
        self.assertFalse(self.clamshell.output_is_active(outputs[2]))


if __name__ == "__main__":
    unittest.main()
