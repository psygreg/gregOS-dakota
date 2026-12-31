#!/usr/bin/env python3
"""Tests for the niri-to-Umbriel configuration translator."""

from __future__ import annotations

import os
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/gregos-overlay/root/usr/libexec/gregos/niri-to-umbriel"


class NiriToUmbrielTests(unittest.TestCase):
    def translate(self, config: str, *extra: str, files: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            input_path = root / "config.kdl"
            input_path.write_text(config, encoding="utf-8")
            for name, content in (files or {}).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            output_path = root / "out/config.toml"
            result = subprocess.run(
                [str(SCRIPT), "--input", str(input_path), "--output", str(output_path), *extra],
                text=True,
                capture_output=True,
                timeout=20,
            )
            result.output_text = output_path.read_text(encoding="utf-8") if output_path.exists() else ""
            return result

    def test_stock_wrapper_maps_to_system_include(self) -> None:
        result = self.translate('include "/etc/niri/config.kdl"\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = tomllib.loads(result.output_text)
        self.assertEqual(
            data["include"]["files"], ["/etc/xdg/umbriel/config.toml"]
        )
        self.assertNotIn("keybinds", data)

    def test_translates_user_overrides(self) -> None:
        config = """
        include "/etc/niri/config.kdl"
        include optional=true "gregos-display.kdl"
        include "noctalia.kdl"

        debug {
            honor-xdg-activation-with-invalid-serial
            disable-direct-scanout
        }
        input {
            mouse {
                accel-profile "flat"
                accel-speed 0.0
            }
            touchpad { tap; }
            focus-follows-mouse max-scroll-amount="0%"
        }
        cursor {
            xcursor-theme "Adwaita"
            xcursor-size 26
        }
        layout {
            gaps 8
            default-column-width { proportion 0.5; }
        }
        environment {
            GTK_IM_MODULE "simple"
        }
        binds {
            Mod+Space { spawn-sh "noctalia msg panel-toggle launcher"; }
            Mod+A { focus-column-left; }
            Mod+WheelScrollDown cooldown-ms=150 { focus-workspace-down; }
            XF86AudioRaiseVolume allow-when-locked=true { spawn-sh "noctalia msg volume-up"; }
            Mod+Shift+E { spawn-sh "niri-resume save-quit || niri msg action quit"; }
        }
        window-rule {
            match app-id="dev.noctalia.Noctalia"
            open-floating true
            default-column-width { proportion 0.421875; }
            default-window-height { proportion 0.6388889; }
        }
        window-rule {
            geometry-corner-radius 16
            clip-to-geometry true
        }
        output "DP-1" {
            mode "2560x1440@144"
            scale 1.0
            position 0 0
        }
        spawn-at-startup "niri-resume" "restore"
        """
        result = self.translate(config, files={"gregos-display.kdl": "", "noctalia.kdl": ""})
        self.assertEqual(result.returncode, 0, result.stderr)
        data = tomllib.loads(result.output_text)

        self.assertIn("/etc/xdg/umbriel/config.toml", data["include"]["files"])
        # The system config already includes these per-user optional layers;
        # repeating them in the user config makes Umbriel skip them as duplicates.
        self.assertNotIn("optional", data["include"])
        self.assertTrue(data["general"]["focus_on_activate"])
        self.assertIn("umbriel-resume restore", data["general"]["autostart"])
        self.assertEqual(data["environment"]["GTK_IM_MODULE"], "simple")
        self.assertEqual(data["input"]["mouse"], {"accel_profile": "flat", "sensitivity": 0.0})
        self.assertTrue(data["input"]["touchpad"]["tap"])
        self.assertEqual(
            data["input"]["focus"],
            {"follows_mouse": "sloppy", "follows_mouse_max_scroll": 0.0},
        )
        self.assertEqual(data["input"]["cursor"], {"theme": "Adwaita", "size": 26})
        self.assertEqual(data["layout"]["gap"], 8)
        self.assertEqual(data["layout"]["scrolling"]["default_extent_fraction"], 0.5)
        self.assertEqual(data["keybinds"]["Mod+A"], "window-focus-left")
        self.assertEqual(
            data["keybinds"]["Mod+WheelDown"], {"action": "workspace-next", "cooldown_ms": 150}
        )
        self.assertEqual(
            data["keybinds"]["XF86AudioRaiseVolume"],
            {"action": "spawn noctalia msg volume-up", "allow_when_locked": True},
        )
        self.assertIn("umbriel-resume save-quit", data["keybinds"]["Mod+Shift+E"])
        self.assertIn("umbriel msg session-quit skip-confirmation", data["keybinds"]["Mod+Shift+E"])
        rules = data["window_rule"]
        floating = [r for r in rules if r.get("default_floating")]
        self.assertEqual(len(floating), 1)
        self.assertEqual(floating[0]["match"]["app_id"], "dev.noctalia.Noctalia")
        self.assertEqual(
            floating[0]["default_floating_size"], {"width": 0.421875, "height": 0.6388889}
        )
        self.assertTrue(any(r.get("corner_radius") == 16 for r in rules))
        self.assertEqual(data["output"]["DP-1"]["mode"], "2560x1440@144")
        self.assertEqual(data["output"]["DP-1"]["position"], [0, 0])

    def test_optional_includes_survive_without_system_include(self) -> None:
        result = self.translate(
            'include "noctalia.kdl"\ninclude optional=true "gregos-display.kdl"\n'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = tomllib.loads(result.output_text)
        self.assertNotIn("files", data["include"])
        self.assertEqual(
            data["include"]["optional"]["files"],
            [
                "~/.config/umbriel/noctalia.toml",
                "~/.config/umbriel/gregos-display.toml",
            ],
        )

    def test_relative_include_is_inlined(self) -> None:
        result = self.translate(
            'include "extra.kdl"\n',
            files={"extra.kdl": "layout { gaps 12; }\nenvironment { QT_IM_MODULE \"compose\"; }\n"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = tomllib.loads(result.output_text)
        self.assertEqual(data["layout"]["gap"], 12)
        self.assertEqual(data["environment"]["QT_IM_MODULE"], "compose")

    def test_refuses_overwrite_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            input_path = root / "config.kdl"
            input_path.write_text('include "/etc/niri/config.kdl"\n', encoding="utf-8")
            output_path = root / "config.toml"
            output_path.write_text("old\n", encoding="utf-8")
            env = dict(os.environ)
            first = subprocess.run(
                [str(SCRIPT), "--input", str(input_path), "--output", str(output_path)],
                env=env,
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertNotEqual(first.returncode, 0)
            self.assertEqual(output_path.read_text(), "old\n")
            second = subprocess.run(
                [str(SCRIPT), "--input", str(input_path), "--output", str(output_path), "--force"],
                env=env,
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("[include]", output_path.read_text())

    def test_unknown_action_is_reported_and_skipped(self) -> None:
        result = self.translate(
            'binds { Mod+X { totally-unknown-action; } Mod+Y { close-window; } }\n'
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("totally-unknown-action", result.stderr)
        data = tomllib.loads(result.output_text)
        self.assertNotIn("Mod+X", data["keybinds"])
        self.assertEqual(data["keybinds"]["Mod+Y"], "window-close")


if __name__ == "__main__":
    unittest.main()
