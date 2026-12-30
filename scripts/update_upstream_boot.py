#!/usr/bin/env python3
"""Advance the pinned upstream signed boot images to the current :testing tags.

The fork reuses the signed kernel, modules, initramfs and EFI binaries from
projectbluefin/dakota's gaming images. This updater resolves the upstream
:testing tags, checks that both the AMD/Intel and NVIDIA images carry the same
upstream revision and source labels, and rewrites pin/upstream-boot.env only
after both images pass validation. On any mismatch or registry error the
existing pin is left untouched (fail closed).
"""

from __future__ import annotations

from dataclasses import dataclass
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PIN_PATH = ROOT / "pin/upstream-boot.env"
REGISTRY = "https://ghcr.io"
UPSTREAM_SOURCE = "https://github.com/projectbluefin/dakota"
DEFAULT_IMAGE = "ghcr.io/projectbluefin/dakota-gaming"
NVIDIA_IMAGE = "ghcr.io/projectbluefin/dakota-nvidia-gaming"
PIN_KEYS = {
    "DEFAULT_BOOT_IMAGE": DEFAULT_IMAGE,
    "NVIDIA_BOOT_IMAGE": NVIDIA_IMAGE,
}
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")
REVISION_RE = re.compile(r"[0-9a-f]{40}")
MANIFEST_TYPES = (
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
)
INDEX_TYPES = (
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
)
ACCEPT = ", ".join((*INDEX_TYPES, *MANIFEST_TYPES))


@dataclass(frozen=True)
class ImageInfo:
    image: str
    tag: str
    digest: str
    revision: str
    source: str


def _http_get(url: str, token: str | None = None, accept: str | None = None,
              timeout: float = 30.0) -> tuple[bytes, dict[str, str]]:
    headers = {"User-Agent": "gregos-dakota-boot-updater"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if accept:
        headers["Accept"] = accept
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(), {key.lower(): value for key, value in response.headers.items()}


def _registry_token(repo: str, timeout: float = 30.0) -> str:
    query = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{repo}:pull"})
    body, _ = _http_get(f"{REGISTRY}/token?{query}", timeout=timeout)
    token = json.loads(body).get("token")
    if not isinstance(token, str) or not token:
        raise ValueError(f"registry returned no pull token for {repo}")
    return token


def fetch_image(image: str, tag: str = "testing", timeout: float = 30.0) -> ImageInfo:
    """Resolve a GHCR image tag to its manifest digest and validated OCI labels."""
    repo = image.removeprefix("ghcr.io/")
    token = _registry_token(repo, timeout=timeout)
    base = f"{REGISTRY}/v2/{repo}"
    raw, headers = _http_get(f"{base}/manifests/{tag}", token, ACCEPT, timeout=timeout)
    digest = headers.get("docker-content-digest", "").strip()
    if not digest:
        digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    if not DIGEST_RE.fullmatch(digest):
        raise ValueError(f"{image}:{tag}: invalid manifest digest {digest!r}")
    manifest = json.loads(raw)
    media_type = manifest.get("mediaType", "")
    if media_type in INDEX_TYPES or "manifests" in manifest:
        entries = manifest.get("manifests", [])
        chosen = next(
            (entry for entry in entries
             if entry.get("platform", {}).get("os") == "linux"
             and entry.get("platform", {}).get("architecture") == "amd64"),
            None,
        )
        if chosen is None or not isinstance(chosen.get("digest"), str):
            raise ValueError(f"{image}:{tag}: index has no linux/amd64 manifest")
        if not DIGEST_RE.fullmatch(chosen["digest"]):
            raise ValueError(f"{image}:{tag}: invalid platform manifest digest {chosen['digest']!r}")
        raw, _ = _http_get(f"{base}/manifests/{chosen['digest']}", token,
                           ", ".join(MANIFEST_TYPES), timeout=timeout)
        manifest = json.loads(raw)
    config_digest = manifest.get("config", {}).get("digest")
    if not isinstance(config_digest, str) or not DIGEST_RE.fullmatch(config_digest):
        raise ValueError(f"{image}:{tag}: manifest has no valid config digest")
    config_raw, _ = _http_get(f"{base}/blobs/{config_digest}", token, timeout=timeout)
    labels = json.loads(config_raw).get("config", {}).get("Labels") or {}
    if not isinstance(labels, dict):
        labels = {}
    revision = labels.get("org.opencontainers.image.revision", "")
    source = labels.get("org.opencontainers.image.source", "")
    if not isinstance(revision, str) or not REVISION_RE.fullmatch(revision):
        raise ValueError(f"{image}:{tag}: missing or invalid upstream revision label")
    if source != UPSTREAM_SOURCE:
        raise ValueError(f"{image}:{tag}: unexpected upstream source label {source!r}")
    return ImageInfo(image=image, tag=tag, digest=digest, revision=revision, source=source)


def resolve_pin(tag: str = "testing", fetcher=fetch_image) -> dict[str, str]:
    default = fetcher(PIN_KEYS["DEFAULT_BOOT_IMAGE"], tag)
    nvidia = fetcher(PIN_KEYS["NVIDIA_BOOT_IMAGE"], tag)
    if default.revision != nvidia.revision:
        raise ValueError(
            "upstream variants disagree on revision "
            f"({default.image}={default.revision}, {nvidia.image}={nvidia.revision}); "
            "refusing to pin a mismatched boot pair"
        )
    if not DIGEST_RE.fullmatch(default.digest) or not DIGEST_RE.fullmatch(nvidia.digest):
        raise ValueError("resolved image digest is not a sha256 manifest digest")
    return {
        "DEFAULT_BOOT_IMAGE": f"{default.image}@{default.digest}",
        "NVIDIA_BOOT_IMAGE": f"{nvidia.image}@{nvidia.digest}",
        "_revision": default.revision,
    }


def update_pin_text(text: str, images: dict[str, str]) -> str:
    updated = text
    for key in PIN_KEYS:
        value = images[key]
        pattern = re.compile(rf"^{re.escape(key)}=[^\n]*$", re.MULTILINE)
        matches = pattern.findall(updated)
        if len(matches) != 1:
            raise ValueError(f"{key}: expected exactly one pin line, found {len(matches)}")
        updated = pattern.sub(lambda _: f"{key}={value}", updated, count=1)
    return updated


def update_pin_file(path: Path, images: dict[str, str], dry_run: bool = False) -> bool:
    original = path.read_text()
    updated = update_pin_text(original, images)
    if updated == original:
        return False
    if not dry_run:
        mode = path.stat().st_mode & 0o777
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as handle:
            handle.write(updated)
            temporary = Path(handle.name)
        try:
            os.chmod(temporary, mode)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    return True


def main(argv: list[str] | None = None, fetcher=None) -> int:
    if fetcher is None:
        fetcher = fetch_image
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pin", type=Path, default=PIN_PATH, help="pin file to update")
    parser.add_argument("--tag", default="testing", help="upstream image tag to resolve")
    parser.add_argument("--dry-run", action="store_true", help="report without writing")
    args = parser.parse_args(argv)
    try:
        images = resolve_pin(args.tag, fetcher=fetcher)
        changed = update_pin_file(args.pin, images, dry_run=args.dry_run)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
            urllib.error.URLError) as exc:
        print(f"update_upstream_boot: {exc}; keeping existing pin", file=sys.stderr)
        return 1
    if changed:
        verb = "would update" if args.dry_run else "updated"
        print(f"{verb} {args.pin} to upstream {args.tag} revision {images['_revision']}")
        print(f"  DEFAULT_BOOT_IMAGE={images['DEFAULT_BOOT_IMAGE']}")
        print(f"  NVIDIA_BOOT_IMAGE={images['NVIDIA_BOOT_IMAGE']}")
    else:
        print(f"{args.pin} already at upstream {args.tag} revision {images['_revision']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
