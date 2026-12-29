#!/bin/bash
# Build files/gregos-payload/root using a throwaway Fedora 45 container.
# Requires podman; network access; optional GITHUB_TOKEN for API rate limits.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
out="$repo/files/gregos-payload/root"
image="${PAYLOAD_FEDORA_IMAGE:-registry.fedoraproject.org/fedora:45}"

mkdir -p "$repo/files/gregos-payload"
rm -rf "$out"
mkdir -p "$out"

podman run --rm \
    --network=host \
    -e GITHUB_TOKEN="${GITHUB_TOKEN:-}" \
    -v "$repo/scripts/payload-inner.sh:/payload-inner.sh:ro,Z" \
    -v "$out:/out:Z" \
    --entrypoint /bin/bash \
    "$image" /payload-inner.sh

touch "$repo/files/gregos-payload/.keep"
echo "gregos payload ready at $out"
