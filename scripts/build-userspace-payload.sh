#!/bin/bash
# Build files/gregos-payload/root using a throwaway latest-stable Fedora container.
# Requires podman; network access; optional GITHUB_TOKEN for API rate limits.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
out="$repo/files/gregos-payload/root"
image="${PAYLOAD_FEDORA_IMAGE:-registry.fedoraproject.org/fedora:latest}"
# The persistent builder Podman store keeps old images; refresh the moving
# latest tag so payload packages follow the current Fedora stable release.
podman pull "$image"

mkdir -p "$repo/files/gregos-payload"
rm -rf "$out"
mkdir -p "$out"

podman_args=()
if [[ -n "${PERMACACHE_DIR:-}" ]]; then
    cache="${PERMACACHE_DIR%/}/payload"
    mkdir -p "$cache/dnf" "$cache/libdnf5" \
        "$cache/assets/downloads" "$cache/assets/src"
    podman_args+=(
        -e GREGOS_ASSET_CACHE=/var/cache/gregos-assets
        -v "$cache/dnf:/var/cache/dnf:Z"
        -v "$cache/libdnf5:/var/cache/libdnf5:Z"
        -v "$cache/assets:/var/cache/gregos-assets:Z"
    )
fi

# RPM %sysusers scriptlets run systemd-sysusers, which tries to open the
# kernel audit netlink socket. Containers cannot reach it, so systemd logs
# "Failed to connect to audit log, ignoring: Invalid argument" for every
# package with a sysusers scriptlet. It is not a build failure and its
# account-creation audit records belong to the host, not the throwaway payload
# container; keep errors and drop the warning chatter.
podman run --rm \
    --cgroups=disabled \
    --network=host \
    -e GITHUB_TOKEN="${GITHUB_TOKEN:-}" \
    -e SYSTEMD_LOG_LEVEL=err \
    "${podman_args[@]}" \
    -v "$repo/scripts/payload-inner.sh:/payload-inner.sh:ro,Z" \
    -v "$out:/out:Z" \
    --entrypoint /bin/bash \
    "$image" /payload-inner.sh

touch "$repo/files/gregos-payload/.keep"
echo "gregos payload ready at $out"
