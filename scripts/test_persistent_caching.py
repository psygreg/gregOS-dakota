#!/usr/bin/env python3
"""Guard the CI pipeline's persistent-cache invariants.

Unchanged BuildStream elements must survive across workflow runs: the runner
keeps the BuildStream cache, rootful Podman store, boot root and payload caches
under /permacache, while only transient workspace outputs and chunkify scratch
are cleaned. The cache prune must resolve every explicit image target so
shared desktop/server and standard/NVIDIA artifacts are never dropped.
"""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/build.yml"
PRUNE = ROOT / "scripts/prune_buildstream_cache.py"
BOOT = ROOT / "scripts/fetch-upstream-boot.sh"
PAYLOAD = ROOT / "scripts/build-userspace-payload.sh"


class PersistentCachingTests(unittest.TestCase):
    def test_builder_mounts_all_persistent_caches(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        for mount in (
            '-v "$host_permacache:/permacache"',
            '-v "$host_permacache/buildstream:/root/.cache/buildstream"',
            '-v "$host_containers:/var/lib/containers"',
            '-v "$host_scratch:/var/tmp"',
        ):
            self.assertIn(mount, workflow)
        for directory in ("buildstream", "containers", "scratch", "boot", "payload"):
            self.assertIn(f"/permacache/{directory}", workflow)

    def test_cleanup_preserves_persistent_cache_roots(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        start = workflow.index("- name: Clean up build artifacts")
        cleanup = workflow[start:]
        for persistent in (
            "/permacache/buildstream",
            "/permacache/boot",
            "/permacache/payload",
            "rm -rf /permacache/containers ",
        ):
            self.assertNotIn(persistent, cleanup)
        self.assertIn("/permacache/scratch/harpy-chunkify-*", cleanup)
        self.assertIn("/permacache/containers/harpy-chunkify-*", cleanup)
        self.assertNotIn("rm -rf /permacache\n", cleanup)

    def test_prune_keeps_all_four_targets_and_source_cache(self) -> None:
        prune = PRUNE.read_text(encoding="utf-8")
        for element in (
            "oci/bluefin.bst",
            "oci/bluefin-nvidia.bst",
            "oci/bluefin-server.bst",
            "oci/bluefin-server-nvidia.bst",
        ):
            self.assertIn(f'"{element}"', prune)
        self.assertNotIn("-o\", \"server", prune)
        self.assertIn("elementsources/*", prune)
        self.assertIn("source_protos/*/*", prune)
        self.assertIn("prune_refs", prune)
        self.assertIn("prune_cas", prune)

    def test_boot_and_payload_caches_are_digest_or_active_keyed(self) -> None:
        boot = BOOT.read_text(encoding="utf-8")
        self.assertIn("PERMACACHE_DIR%/}/boot", boot)
        self.assertIn('cache_key="$(printf \'%s\' "$image" | sha256sum | cut -d\' \' -f1)"', boot)
        self.assertIn('"$cache_dir/.complete"', boot)
        payload = PAYLOAD.read_text(encoding="utf-8")
        self.assertIn("PERMACACHE_DIR%/}/payload", payload)
        self.assertIn("$cache/dnf:/var/cache/dnf:Z", payload)
        self.assertIn("$cache/libdnf5:/var/cache/libdnf5:Z", payload)
        self.assertIn("$cache/assets:/var/cache/harpy-assets:Z", payload)

    def test_prepull_and_source_fetch_cover_the_same_four_targets(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        targets = (
            "oci/bluefin.bst oci/bluefin-nvidia.bst "
            "oci/bluefin-server.bst oci/bluefin-server-nvidia.bst"
        )
        self.assertGreaterEqual(workflow.count(targets), 2)
        self.assertIn(
            "just bst artifact pull --deps all " + targets,
            workflow,
        )
        self.assertIn(
            "just bst source fetch --deps all " + targets,
            workflow,
        )


if __name__ == "__main__":
    unittest.main()
