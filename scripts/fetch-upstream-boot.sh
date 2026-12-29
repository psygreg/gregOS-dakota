#!/bin/bash
# Extract only the upstream signed boot-layer files from the pinned published
# images into files/upstream-boot/{default,nvidia}/root.
#
# Extracted boot roots are cached in PERMACACHE_DIR/boot/<variant>/<key>.
# When the pinned image digests have not changed, a run copies the cached root
# instead of pulling the ~10 GB upstream image again. When a pin changes, the
# new image is pulled, the cache entry is replaced, and the old image is
# removed so no stale ~10 GB image is left behind.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
pin="${UPSTREAM_BOOT_PIN:-$repo/pin/upstream-boot.env}"
# shellcheck disable=SC1090
source "$pin"

if [[ -n "${PERMACACHE_DIR:-}" ]]; then
    boot_cache="${PERMACACHE_DIR%/}/boot"
else
    boot_cache="${XDG_CACHE_HOME:-$HOME/.cache}/gregos-dakota/upstream-boot"
fi
mkdir -p "$boot_cache"

validate_boot_root() {
    local root="$1"
    [[ -f "$root/usr/lib/bootc/kargs.d/20-lockdown.toml" ]] \
        && [[ -f "$root/usr/lib/dakota/secure-boot/dakota-secure-boot.der" ]] \
        && [[ -d "$root/usr/lib/modules" ]] \
        && [[ -n "$(find "$root/usr/lib/modules" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null)" ]]
}

fetch_boot() {
    local image="$1" name="$2"
    local dest="$repo/files/upstream-boot/$name/root"
    local cache_key cache_dir
    cache_key="$(printf '%s' "$image" | sha256sum | cut -d' ' -f1)"
    cache_dir="$boot_cache/$name/$cache_key"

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

    if [[ -f "$cache_dir/.complete" ]] && validate_boot_root "$cache_dir/root"; then
        echo "== using cached $name boot layer ($cache_key) =="
        rm -rf "$dest"
        mkdir -p "$dest"
        cp -a "$cache_dir/root/." "$dest/"
        echo "restored cached boot layer into $dest"
        return 0
    fi

    echo "== fetching $name boot layer from $image (cache miss) =="
    local tmp_dir="$boot_cache/.tmp-${name}-$$"
    rm -rf "$tmp_dir"
    mkdir -p "$tmp_dir/root"

    local cid="" imgid=""
    cleanup() {
        [[ -n "${cid:-}" ]] && podman rm -f "$cid" >/dev/null 2>&1 || true
        [[ -n "${imgid:-}" ]] && podman rmi -f "$imgid" >/dev/null 2>&1 || true
        rm -rf "$tmp_dir"
    }
    trap cleanup RETURN

    if ! podman image exists "$image" 2>/dev/null; then
        podman pull --platform linux/amd64 "$image"
    fi
    cid="$(podman create --platform linux/amd64 "$image")"
    imgid="$(podman image inspect --format '{{.Id}}' "$image" 2>/dev/null || true)"

    local p found=0
    for p in "${paths[@]}"; do
        mkdir -p "$tmp_dir/root/$(dirname "$p")"
        if podman cp "$cid:/$p" "$tmp_dir/root/$(dirname "$p")/" 2>/dev/null; then
            found=$((found + 1))
        else
            echo "WARNING: $image missing /$p" >&2
        fi
    done
    if [[ -d "$tmp_dir/root/usr/lib/modules" ]]; then
        found=$((found + 1))
    fi
    [[ "$found" -gt 0 ]] || { echo "FATAL: no boot files extracted from $image" >&2; return 1; }
    validate_boot_root "$tmp_dir/root" \
        || { echo "FATAL: pinned boot layer is incomplete (lockdown/cert/modules)" >&2; return 1; }

    # Commit the cache entry atomically, then drop superseded entries for this
    # variant.
    mkdir -p "$boot_cache/$name"
    rm -rf "$cache_dir"
    mv "$tmp_dir" "$cache_dir"
    printf '%s\n' "$image" > "$cache_dir/.complete"
    find "$boot_cache/$name" -mindepth 1 -maxdepth 1 -type d ! -name "$cache_key" \
        -exec rm -rf {} + 2>/dev/null || true

    rm -rf "$dest"
    mkdir -p "$dest"
    cp -a "$cache_dir/root/." "$dest/"
    echo "extracted and cached $found boot paths for $name ($cache_key)"
}

fetch_boot "$DEFAULT_BOOT_IMAGE" default
fetch_boot "$NVIDIA_BOOT_IMAGE" nvidia
