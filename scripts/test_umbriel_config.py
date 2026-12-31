#!/usr/bin/env python3
"""Tests for repairing duplicate optional includes in Umbriel user configs."""

from __future__ import annotations

import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPAIR = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/umbriel-config-repair"
SEED = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/umbriel-config-seed"


class UmbrielConfigRepairTests(unittest.TestCase):
    SYSTEM = """\
[include.optional]
files = [
  "~/.config/umbriel/noctalia.toml",
  "~/.config/umbriel/gregos-display.toml",
]
[general]
show_cheatsheet = false
"""

    def run_repair(self, user_text: str) -> tuple[Path, str]:
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        self.addCleanup(temporary.cleanup)
        system = root / "system.toml"
        config = root / "config.toml"
        system.write_text(self.SYSTEM, encoding="utf-8")
        config.write_text(user_text, encoding="utf-8")
        result = subprocess.run(
            [str(REPAIR), "--config", str(config), "--system-config", str(system)],
            text=True,
            capture_output=True,
            timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return config, config.read_text(encoding="utf-8")

    def test_removes_duplicate_optional_entries_and_keeps_user_ones(self) -> None:
        config, text = self.run_repair(
            """\
# Translated from niri
[include]
files = ["/etc/xdg/umbriel/config.toml"]

[include.optional]
files = ["~/.config/umbriel/noctalia.toml", "~/.config/umbriel/custom.toml"]

[layout]
gap = 8
"""
        )
        data = tomllib.loads(text)
        self.assertEqual(data["include"]["files"], ["/etc/xdg/umbriel/config.toml"])
        self.assertEqual(
            data["include"]["optional"]["files"],
            ["~/.config/umbriel/custom.toml"],
        )
        self.assertEqual(data["layout"]["gap"], 8)
        self.assertIn("# Translated from niri", text)

    def test_removes_section_when_only_duplicates(self) -> None:
        _, text = self.run_repair(
            """\
[include]
files = ["/etc/xdg/umbriel/config.toml"]
[include.optional]
files = ["~/.config/umbriel/noctalia.toml"]
[layout]
gap = 8
"""
        )
        data = tomllib.loads(text)
        self.assertNotIn("optional", data["include"])
        self.assertEqual(data["layout"]["gap"], 8)

    def test_leaves_unrelated_config_untouched(self) -> None:
        original = '[include.optional]\nfiles = ["~/.config/umbriel/noctalia.toml"]\n'
        _, text = self.run_repair(original)
        self.assertEqual(text, original)

    def test_seed_runs_repair(self) -> None:
        self.assertIn("umbriel-config-repair", SEED.read_text())


if __name__ == "__main__":
    unittest.main()
