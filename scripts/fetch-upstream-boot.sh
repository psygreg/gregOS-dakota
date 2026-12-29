#!/bin/bash
# Extract only the upstream signed boot-layer files from the pinned published
# images into files/upstream-boot/{default,nvidia}/root. Uses podman (already
# required by BuildStream) and cleans up each pulled image afterwards to avoid
# leaving ~10 GB per variant behind.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
pin="${UPSTREAM_BOOT_PIN:-$repo/pin/upstream-boot.env}"
# shellcheck disable=SC1090
source "$pin"

fetch_boot() {
    local key="$1" image="$2" name="$3"
    local dest="$repo/files/upstream-boot/$name/root"
    echo "== fetching $name boot layer from $image =="
    rm -rf "$dest"
    mkdir -p "$dest"

    if ! podman image exists "$image" 2>/dev/null; then
        podman pull --platform linux/amd64 "$image"
    fi
    local cid imgid
    cid="$(podman create --platform linux/amd64 "$image")"
    imgid="$(podman image inspect --format '{{.Id}}' "$image" 2>/dev/null || true)"
    cleanup() {
        podman rm -f "$cid" >/dev/null 2>&1 || true
        [[ -n "${imgid:-}" ]] && podman rmi -f "$imgid" >/dev/null 2>&1 || true
    }
    trap cleanup RETURN

    local paths=(
        usr/lib/modules
        usr/lib/dakota/secure-boot
        usr/libexec/dakota-secure-boot
        usr/lib/systemd/system/dakota-secure-boot-update.service
        usr/lib/systemd/system/multi-user.target.wants/dakota-secure-boot-update.service
        usr/lib/systemd/boot/efi/systemd-bootx64.efi.signed
        usr/libexec/fwupd/efi/fwupdx64.efi.signed
        usr/lib/bootc/kargs.d/20-lockdown.toml
    )
    local p found=0
    for p in "${paths[@]}"; do
        mkdir -p "$dest/$(dirname "$p")"
        if podman cp "$cid:/$p" "$dest/$(dirname "$p")/" 2>/dev/null; then
            found=$((found + 1))
        else
            echo "WARNING: $image missing /$p" >&2
        fi
    done
    if [[ -d "$dest/usr/lib/modules" ]]; then
        found=$((found + 1))
    fi
    [[ "$found" -gt 0 ]] || { echo "FATAL: no boot files extracted from $image" >&2; return 1; }
    [[ -f "$dest/usr/lib/bootc/kargs.d/20-lockdown.toml" ]] \
        || { echo "FATAL: pinned boot layer lacks 20-lockdown.toml" >&2; return 1; }
    [[ -f "$dest/usr/lib/dakota/secure-boot/dakota-secure-boot.der" ]] \
        || { echo "FATAL: pinned boot layer lacks Dakota certificate" >&2; return 1; }
    echo "extracted $found boot paths into $dest"
}

fetch_boot default "$DEFAULT_BOOT_IMAGE" default
fetch_boot nvidia "$NVIDIA_BOOT_IMAGE" nvidia
