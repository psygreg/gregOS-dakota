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

    def test_workflow_prunes_images_only_after_parallel_pipelines(self) -> None:
        workflow = WORKFLOW.read_text()
        pipeline_start = workflow.index("cat > /var/tmp/harpy-pipeline.sh")
        pipeline_end = workflow.index("\n          PIPELINE", pipeline_start)
        pipeline = workflow[pipeline_start:pipeline_end]
        self.assertNotIn("podman image prune", pipeline)
        prune_start = workflow.index("- name: Prune superseded cache entries")
        prune_end = workflow.index("- name: Login to GHCR", prune_start)
        self.assertIn(
            "podman image prune -f", workflow[prune_start:prune_end]
        )


if __name__ == "__main__":
    unittest.main()
