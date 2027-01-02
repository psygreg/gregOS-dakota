#!/usr/bin/env python3
"""Tests for the dynamic swapfile manager helpers."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SWAP_MANAGER = ROOT / "files/swapfile/harpy-swap-manager"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_loader(
        name, importlib.machinery.SourceFileLoader(name, str(path))
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


PROC_SWAPS = """Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority
/var/swap/swapfile\t\tfile\t\t2097148\t\t1048574\t\t1000
/var/swap/swapfile.1\t\tfile\t\t2097148\t\t512\t\t999
"""

PSI = """some avg10=5.50 avg60=1.00 avg300=0.00 total=1234
full avg10=0.25 avg60=0.00 avg300=0.00 total=100
"""


class SwapManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manager = load_module("harpy_swap_manager", SWAP_MANAGER)

    def entries(self):
        return self.manager.parse_proc_swaps(PROC_SWAPS)

    def test_parse_proc_swaps(self) -> None:
        entries = self.entries()
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].filename, "/var/swap/swapfile")
        self.assertEqual(entries[0].size_kib, 2097148)
        self.assertEqual(entries[0].used_kib, 1048574)
        self.assertEqual(entries[0].priority, 1000)
        self.assertEqual(entries[1].free_kib, 2097148 - 512)

    def test_parse_psi_and_pressure_thresholds(self) -> None:
        metrics = self.manager.parse_psi(PSI)
        self.assertAlmostEqual(metrics["some"]["avg10"], 5.50)
        self.assertAlmostEqual(metrics["full"]["total"], 100.0)
        self.assertTrue(self.manager.pressure_active(metrics))
        calm = {"some": {"avg10": 4.9}, "full": {"avg10": 0.4}}
        self.assertFalse(self.manager.pressure_active(calm))
        self.assertTrue(self.manager.pressure_active({"some": {"avg10": 0.0}, "full": {"avg10": 0.5}}))

    def test_dynamic_block_names_and_priorities(self) -> None:
        self.assertIsNone(self.manager.dynamic_index("/var/swap/swapfile"))
        self.assertEqual(self.manager.dynamic_index("/var/swap/swapfile.7"), 7)
        self.assertIsNone(self.manager.dynamic_index("/tmp/swapfile.7"))
        self.assertIsNone(self.manager.dynamic_index("/var/swap/swapfile.old"))
        self.assertEqual(self.manager.block_priority(1), 999)
        self.assertEqual(self.manager.next_block_index(["/var/swap/swapfile"]), 1)
        self.assertEqual(
            self.manager.next_block_index(
                ["/var/swap/swapfile", "/var/swap/swapfile.2", "/var/swap/swapfile.4"]
            ),
            5,
        )

    def test_should_grow_requires_pressure_full_swap_and_disk_room(self) -> None:
        entries = self.entries()
        nearly_full = [
            self.manager.SwapEntry("/var/swap/swapfile", "file", 2097148, 2097000, 1000),
            self.manager.SwapEntry("/var/swap/swapfile.1", "file", 2097148, 2097000, 999),
        ]
        free = 10 * 1024**3
        self.assertTrue(self.manager.should_grow(True, nearly_full, free, 100.0, 0.0))
        self.assertFalse(self.manager.should_grow(False, nearly_full, free, 100.0, 0.0))
        self.assertFalse(self.manager.should_grow(True, entries, free, 100.0, 0.0))
        self.assertFalse(self.manager.should_grow(True, nearly_full, free - 1, 100.0, 0.0))
        self.assertFalse(self.manager.should_grow(True, nearly_full, free, 10.0, 0.0))
        self.assertFalse(self.manager.should_grow(True, [], free, 100.0, 0.0))

    def test_removal_picks_lowest_priority_dynamic_block(self) -> None:
        entries = [
            self.manager.SwapEntry("/var/swap/swapfile", "file", 2097148, 0, 1000),
            self.manager.SwapEntry("/var/swap/swapfile.1", "file", 2097148, 0, 999),
            self.manager.SwapEntry("/var/swap/swapfile.2", "file", 2097148, 0, 998),
        ]
        candidate = self.manager.removal_candidate(entries)
        self.assertIsNotNone(candidate)
        self.assertEqual(candidate.filename, "/var/swap/swapfile.2")
        self.assertIsNone(
            self.manager.removal_candidate([entries[0]])
        )

    def test_can_swapoff_requires_room_in_higher_priority_blocks(self) -> None:
        initial = self.manager.SwapEntry("/var/swap/swapfile", "file", 1000, 600, 1000)
        candidate = self.manager.SwapEntry("/var/swap/swapfile.1", "file", 1000, 400, 999)
        self.assertTrue(self.manager.can_swapoff(candidate, [initial, candidate]))
        full_initial = self.manager.SwapEntry("/var/swap/swapfile", "file", 1000, 1000, 1000)
        self.assertFalse(self.manager.can_swapoff(candidate, [full_initial, candidate]))
        empty = self.manager.SwapEntry("/var/swap/swapfile.1", "file", 1000, 0, 999)
        self.assertTrue(self.manager.can_swapoff(empty, [full_initial, empty]))

    def test_create_block_prefers_fallocate_after_nocow_with_dd_fallback(self) -> None:
        for fallocate_rc in (0, 1):
            with self.subTest(fallocate_rc=fallocate_rc), tempfile.TemporaryDirectory() as tmp:
                calls = []

                def fake_run(argv, **kwargs):
                    calls.append(argv)
                    rc = fallocate_rc if argv[0] == "fallocate" else 0
                    return subprocess.CompletedProcess(argv, rc)

                with (
                    mock.patch.object(self.manager, "SWAP_DIR", tmp),
                    mock.patch.object(self.manager, "disk_free_bytes", return_value=20 * 1024**3),
                    mock.patch.object(self.manager, "filesystem_type", return_value="btrfs"),
                    mock.patch.object(self.manager.subprocess, "run", side_effect=fake_run),
                ):
                    self.assertTrue(self.manager.create_swap_block(1))

                names = [argv[0] for argv in calls]
                self.assertEqual(names[:2], ["chattr", "fallocate"])
                if fallocate_rc == 0:
                    self.assertNotIn("dd", names)
                else:
                    self.assertEqual(names[2], "dd")
                self.assertEqual(names[-2:], ["mkswap", "swapon"])
                self.assertIn(str(Path(tmp) / "swapfile.1"), calls[-1])
                self.assertIn("999", calls[-1])

    def test_cleanup_stale_blocks_keeps_active_and_initial(self) -> None:
        original = self.manager.SWAP_DIR
        self.addCleanup(setattr, self.manager, "SWAP_DIR", original)
        with tempfile.TemporaryDirectory() as tmp:
            self.manager.SWAP_DIR = tmp
            directory = Path(tmp)
            for name in ("swapfile", "swapfile.1", "swapfile.2", "notes"):
                (directory / name).write_bytes(b"x")
            active = {str(directory / "swapfile"), str(directory / "swapfile.1")}
            removed = self.manager.cleanup_stale_blocks(active)
            self.assertEqual(removed, 1)
            self.assertTrue((directory / "swapfile").exists())
            self.assertTrue((directory / "swapfile.1").exists())
            self.assertFalse((directory / "swapfile.2").exists())
            self.assertTrue((directory / "notes").exists())


if __name__ == "__main__":
    unittest.main()
