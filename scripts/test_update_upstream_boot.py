#!/usr/bin/env python3
"""Tests for the upstream signed boot image pin updater."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import sys

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "scripts"))
import update_upstream_boot as updater  # noqa: E402

SHA_A = "a" * 40
SHA_B = "b" * 40
DIGEST_D = "sha256:" + "1" * 64
DIGEST_N = "sha256:" + "2" * 64

PIN_TEMPLATE = """\
# comment kept
DEFAULT_BOOT_IMAGE=ghcr.io/projectbluefin/dakota-gaming@sha256:{old_d}
NVIDIA_BOOT_IMAGE=ghcr.io/projectbluefin/dakota-nvidia-gaming@sha256:{old_n}
# trailing comment
"""


def make_info(image: str, digest: str, revision: str) -> updater.ImageInfo:
    return updater.ImageInfo(image=image, tag="testing", digest=digest,
                             revision=revision, source=updater.UPSTREAM_SOURCE)


class UpdatePinTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "upstream-boot.env"
        self.path.write_text(PIN_TEMPLATE.format(old_d="0" * 64, old_n="0" * 64))

    def write_result(self, default_rev=SHA_B, nvidia_rev=SHA_B,
                     default_digest=DIGEST_D, nvidia_digest=DIGEST_N):
        def fetcher(image, tag):
            if image == updater.DEFAULT_IMAGE:
                return make_info(image, default_digest, default_rev)
            return make_info(image, nvidia_digest, nvidia_rev)
        with mock.patch.object(updater, "fetch_image", side_effect=fetcher):
            return updater.main(["--pin", str(self.path)])

    def test_updates_both_digests_and_preserves_comments(self):
        result = self.write_result()
        self.assertEqual(result, 0)
        text = self.path.read_text()
        self.assertIn("# comment kept", text)
        self.assertIn("# trailing comment", text)
        self.assertIn(f"DEFAULT_BOOT_IMAGE=ghcr.io/projectbluefin/dakota-gaming@{DIGEST_D}", text)
        self.assertIn(f"NVIDIA_BOOT_IMAGE=ghcr.io/projectbluefin/dakota-nvidia-gaming@{DIGEST_N}", text)

    def test_unchanged_pin_is_not_rewritten(self):
        images = {"DEFAULT_BOOT_IMAGE": f"{updater.DEFAULT_IMAGE}@{DIGEST_D}",
                  "NVIDIA_BOOT_IMAGE": f"{updater.NVIDIA_IMAGE}@{DIGEST_N}", "_revision": SHA_B}
        updater.update_pin_file(self.path, images)
        before = self.path.read_text()
        self.assertFalse(updater.update_pin_file(self.path, images))
        self.assertEqual(self.path.read_text(), before)
        result = self.write_result()
        self.assertEqual(result, 0)
        self.assertEqual(self.path.read_text(), before)

    def test_dry_run_reports_without_writing(self):
        before = self.path.read_text()
        with mock.patch.object(updater, "fetch_image", side_effect=lambda image, tag: make_info(
                image, DIGEST_D if image == updater.DEFAULT_IMAGE else DIGEST_N, SHA_B)):
            result = updater.main(["--pin", str(self.path), "--dry-run"])
        self.assertEqual(result, 0)
        self.assertEqual(self.path.read_text(), before)

    def test_mismatched_upstream_revisions_fail_closed(self):
        before = self.path.read_text()
        self.assertNotEqual(self.write_result(default_rev=SHA_A, nvidia_rev=SHA_B), 0)
        self.assertEqual(self.path.read_text(), before)

    def test_bad_digest_fails_closed(self):
        before = self.path.read_text()
        self.assertNotEqual(self.write_result(default_digest="sha256:not-a-digest"), 0)
        self.assertEqual(self.path.read_text(), before)

    def test_registry_error_fails_closed(self):
        before = self.path.read_text()
        with mock.patch.object(updater, "fetch_image", side_effect=updater.urllib.error.URLError("offline")):
            result = updater.main(["--pin", str(self.path)])
        self.assertEqual(result, 1)
        self.assertEqual(self.path.read_text(), before)

    def test_missing_pin_line_fails_closed(self):
        self.path.write_text("DEFAULT_BOOT_IMAGE=only-one\n")
        before = self.path.read_text()
        self.assertNotEqual(self.write_result(), 0)
        self.assertEqual(self.path.read_text(), before)


class RegistryParsingTests(unittest.TestCase):
    def test_fetch_image_resolves_index_config_and_labels(self):
        manifest = {"mediaType": updater.MANIFEST_TYPES[0],
                    "config": {"digest": "sha256:" + "c" * 64}}
        index = {"mediaType": updater.INDEX_TYPES[0],
                 "manifests": [{"digest": "sha256:" + "e" * 64,
                                "platform": {"os": "linux", "architecture": "arm64"}},
                               {"digest": "sha256:" + "f" * 64,
                                "platform": {"os": "linux", "architecture": "amd64"}}]}
        config = {"config": {"Labels": {
            "org.opencontainers.image.source": updater.UPSTREAM_SOURCE,
            "org.opencontainers.image.revision": SHA_A,
        }}}
        bodies = {
            "token": (json.dumps({"token": "tok"}).encode(), {}),
            "index": (json.dumps(index).encode(),
                      {"docker-content-digest": DIGEST_D}),
            "manifest": (json.dumps(manifest).encode(), {}),
            "config": (json.dumps(config).encode(), {}),
        }
        calls = []

        def fake_get(url, token=None, accept=None, timeout=30.0):
            calls.append(url)
            if "/token?" in url:
                return bodies["token"]
            if url.endswith("/manifests/testing"):
                return bodies["index"]
            if url.endswith("/manifests/sha256:" + "f" * 64):
                return bodies["manifest"]
            if "/blobs/" in url:
                return bodies["config"]
            raise AssertionError(url)

        with mock.patch.object(updater, "_http_get", side_effect=fake_get):
            info = updater.fetch_image(updater.DEFAULT_IMAGE, "testing")
        self.assertEqual(info.digest, DIGEST_D)
        self.assertEqual(info.revision, SHA_A)
        self.assertEqual(info.source, updater.UPSTREAM_SOURCE)
        self.assertTrue(any(url.endswith("/manifests/sha256:" + "f" * 64) for url in calls))

    def test_fetch_image_rejects_wrong_source_label(self):
        def fake_get(url, token=None, accept=None, timeout=30.0):
            if "/token?" in url:
                return json.dumps({"token": "tok"}).encode(), {}
            if "/manifests/" in url:
                return json.dumps({
                    "mediaType": updater.MANIFEST_TYPES[0],
                    "config": {"digest": "sha256:" + "c" * 64},
                }).encode(), {"docker-content-digest": DIGEST_D}
            return json.dumps({"config": {"Labels": {
                "org.opencontainers.image.source": "https://example.invalid/fork",
                "org.opencontainers.image.revision": SHA_A,
            }}}).encode(), {}

        with mock.patch.object(updater, "_http_get", side_effect=fake_get):
            with self.assertRaises(ValueError):
                updater.fetch_image(updater.DEFAULT_IMAGE, "testing")


if __name__ == "__main__":
    unittest.main()
