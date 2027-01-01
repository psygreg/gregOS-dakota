#!/usr/bin/env python3
"""Tests for the CI pipeline log helper (avoids uutils tee panics)."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CI_TEE = ROOT / "scripts/ci_tee.py"
WORKFLOW = ROOT / ".github/workflows/build.yml"


class CiTeeTests(unittest.TestCase):
    def test_duplicates_and_prefixes_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            log = Path(temporary) / "pipeline.log"
            payload = b"line one\nline two\n"
            result = subprocess.run(
                [
                    "python3",
                    str(CI_TEE),
                    "--log",
                    str(log),
                    "--prefix",
                    "[desktop] ",
                ],
                input=payload,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(log.read_bytes(), payload)
            self.assertEqual(
                result.stdout, b"[desktop] line one\n[desktop] line two\n"
            )

    def test_workflow_does_not_pipe_through_uutils_tee(self) -> None:
        workflow = WORKFLOW.read_text()
        self.assertNotIn("| tee ", workflow)
        self.assertIn("scripts/ci_tee.py", workflow)
        self.assertIn("${GITHUB_WORKSPACE}/scripts/ci_tee.py", workflow)

    def test_workflow_uses_one_build_and_prunes_after_pipeline(self) -> None:
        workflow = WORKFLOW.read_text()
        pipeline_start = workflow.index("cat > /var/tmp/harpy-pipeline.sh")
        pipeline_end = workflow.index("\n          PIPELINE", pipeline_start)
        pipeline = workflow[pipeline_start:pipeline_end]
        self.assertNotIn("podman image prune", pipeline)
        self.assertIn("just bst build \\\n", pipeline)
        for element in (
            "oci/bluefin.bst",
            "oci/bluefin-nvidia.bst",
            "oci/bluefin-server.bst",
            "oci/bluefin-server-nvidia.bst",
        ):
            self.assertIn(element, pipeline)
        self.assertNotIn("run_variant", workflow)
        prune_start = workflow.index("- name: Prune superseded cache entries")
        prune_end = workflow.index("- name: Login to GHCR", prune_start)
        prune = workflow[prune_start:prune_end]
        self.assertIn("podman image prune -f", prune)
        self.assertIn("if: always()", prune)
        self.assertNotIn("if: ${{ success() }}", prune)
        cancel_start = workflow.index("- name: Restart builder on cancellation")
        cancel_end = workflow.index("- name: Clean up build artifacts", cancel_start)
        cancel = workflow[cancel_start:cancel_end]
        self.assertIn("if: ${{ cancelled() }}", cancel)
        self.assertIn('docker restart -t 10 "$builder"', cancel)
        self.assertLess(cancel_start, prune_start)


if __name__ == "__main__":
    unittest.main()
