#!/usr/bin/env python3
"""Unit tests for the explicit desktop/server BuildStream variant layout."""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/build.yml"
JUSTFILE = ROOT / "Justfile"


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


class VariantLayoutTests(unittest.TestCase):
    def test_desktop_only_deps_are_separate_from_common_and_server(self) -> None:
        common = read("elements/bluefin/deps.bst")
        desktop = read("elements/bluefin/deps-desktop.bst")
        server = read("elements/harpy/server-deps.bst")
        for element in (
            "bluefin/nwg-look.bst",
            "bluefin/bluefin-docs.bst",
            "bluefin/wallpapers.bst",
            "bluefin/ddcutil.bst",
        ):
            self.assertNotIn(element, common)
            self.assertIn(element, desktop)
        for element in ("harpy/docker.bst", "harpy/server-config.bst"):
            self.assertNotIn(element, common)
            self.assertIn(element, server)
        self.assertNotIn("server == true", common)
        self.assertNotIn("server == false", common)

    def test_explicit_stacks_wire_common_desktop_and_server(self) -> None:
        self.assertIn("bluefin/deps.bst", read("elements/oci/layers/bluefin-stack.bst"))
        self.assertNotIn("oci/os-release.bst", read("elements/oci/layers/bluefin-stack.bst"))
        desktop = read("elements/oci/layers/bluefin-desktop-stack.bst")
        server = read("elements/oci/layers/bluefin-server-stack.bst")
        self.assertIn("bluefin/deps-desktop.bst", desktop)
        self.assertIn("oci/os-release.bst", desktop)
        self.assertIn("harpy/server-deps.bst", server)
        self.assertIn("oci/os-release-server.bst", server)
        self.assertNotIn("bluefin/deps-desktop.bst", server)

    def test_top_level_elements_reuse_their_bases(self) -> None:
        self.assertIn("oci/bluefin-base.bst", read("elements/oci/bluefin.bst"))
        self.assertIn("oci/bluefin-nvidia-base.bst", read("elements/oci/bluefin-nvidia.bst"))
        self.assertIn("oci/bluefin-server-base.bst", read("elements/oci/bluefin-server.bst"))
        self.assertIn(
            "oci/bluefin-server-nvidia-base.bst",
            read("elements/oci/bluefin-server-nvidia.bst"),
        )
        nvidia_base = read("elements/oci/bluefin-nvidia-base.bst")
        self.assertIn("oci/bluefin-base.bst", nvidia_base)
        self.assertIn("oci/bluefin-nvidia.bst", nvidia_base)
        server_nvidia_base = read("elements/oci/bluefin-server-nvidia-base.bst")
        self.assertIn("oci/bluefin-server-base.bst", server_nvidia_base)
        self.assertNotIn("server == true", server_nvidia_base)

    def test_server_os_release_flavor_is_unconditional(self) -> None:
        server = read("include/os-release-server.yml")
        self.assertIn('IMAGE_FLAVOR: "server"', server)
        self.assertNotIn("gaming == true", server)
        self.assertIn("os-release-server.yml", read("elements/oci/os-release-server.bst"))
        self.assertIn(
            "os-release-server.yml",
            read("elements/bluefin-nvidia/os-release-server.bst"),
        )
        self.assertNotIn("server == true", read("project.conf"))

    def test_workflow_builds_all_four_targets_in_one_invocation(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("BUILD_SERVER", workflow)
        self.assertNotIn("run_variant", workflow)
        self.assertNotIn("-o server", workflow)
        self.assertIn(
            "just bst build \\\n"
            "            oci/bluefin.bst oci/bluefin-nvidia.bst \\\n"
            "            oci/bluefin-server.bst oci/bluefin-server-nvidia.bst\n",
            workflow,
        )
        self.assertIn(
            "just bst source fetch --deps all oci/bluefin.bst "
            "oci/bluefin-nvidia.bst oci/bluefin-server.bst "
            "oci/bluefin-server-nvidia.bst",
            workflow,
        )

    def test_justfile_maps_variants_to_explicit_elements(self) -> None:
        justfile = JUSTFILE.read_text(encoding="utf-8")
        self.assertNotIn("BUILD_SERVER", justfile)
        self.assertNotIn("-o server", justfile)
        for element in (
            "oci/bluefin.bst",
            "oci/bluefin-nvidia.bst",
            "oci/bluefin-server.bst",
            "oci/bluefin-server-nvidia.bst",
        ):
            self.assertIn(element, justfile)
        self.assertIsNone(re.search(r"server\)\s+ELEMENT=\"oci/bluefin\.bst\"", justfile))


if __name__ == "__main__":
    unittest.main()
