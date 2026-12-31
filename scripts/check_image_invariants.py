#!/usr/bin/env python3
"""Guard the fork-specific image customizations against upstream updates.

The weekly updater only rewrites source pins under elements/ and the pinned
boot digests, but a junction bump can remove overridden elements or shift
patches. This checker runs before the workflow commits anything: if an
upstream update would drop any gregOS change, validation fails and nothing is
pushed. Nix/Home Manager and firmware update behavior are intentionally left
to users and must stay untouched by the updater.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

ABSENT_PATHS = (
    # Removed upstream apps and their build-only dependencies.
    "elements/bluefin/ghostty.bst",
    "elements/bluefin/zig.bst",
    "elements/bluefin/gtk4-layer-shell.bst",
    "elements/bluefin/gnome-software-shim.bst",
    "elements/gaming/steam-native.bst",
    "files/scripts/generate_ghostty_sources.py",
    "files/gnome-software-shim",
    "patches/ghostty",
)

REQUIRED_PATHS = (
    "elements/gregos/overlay.bst",
    "elements/gregos/docker.bst",
    "elements/gregos/server-config.bst",
    "elements/gregos/pinned-boot.bst",
    "elements/gregos/pinned-boot-nvidia.bst",
    "files/secure-boot/dakota-secure-boot",
    "files/gregos-overlay/root/usr/libexec/gregos/etc-users-merge",
    "files/gregos-overlay/root/usr/libexec/gregos/vconsole-karg-migrate",
    "files/gregos-overlay/root/usr/libexec/gregos/console-shim",
    "files/gregos-overlay/root/usr/libexec/gregos/niri-to-umbriel",
    "files/gregos-overlay/root/usr/libexec/gregos/umbriel-display-setup",
    "files/gregos-overlay/root/usr/libexec/gregos/umbriel-config-seed",
    "files/gregos-overlay/root/usr/libexec/gregos/umbriel-config-repair",
    "files/gregos-overlay/root/usr/libexec/gregos/steam-presence-sync",
    "files/gregos-overlay/root/usr/libexec/gregos/gaming-mode",
    "files/gregos-overlay/root/usr/libexec/gregos/greeter-default-session",
    "files/gregos-overlay/root/usr/lib/systemd/system/gregos-steam-presence-sync.service",
    "files/gregos-overlay/root/usr/lib/systemd/system/gregos-steam-presence-sync.path",
    "files/gregos-overlay/root/usr/lib/systemd/system/gregos-steam-presence-sync.timer",
    "files/gregos-overlay/root/usr/lib/systemd/system/run-media-.mount.d/10-gregos-automount-retry.conf",
    "files/gregos-overlay/root/usr/lib/systemd/user/xdg-document-portal.service.d/10-gregos-selfheal.conf",
    "elements/bluefin/cifs-utils.bst",
    "elements/bluefin/talloc.bst",
    "files/gregos-overlay/root/usr/share/gregos/dotfiles/umbriel/config.toml",
    "files/gregos-overlay/root/usr/share/gregos/umbriel/defaults/config.toml",
    "files/gregos-overlay/root/usr/share/dbus-1/services/org.gnome.Console.service",
    "files/gregos-overlay/root/usr/lib/udev/rules.d/60-gregos-drm-permissions.rules",
    "files/gregos-overlay/root/etc/xdg/mimeapps.list",
    "files/gregos-overlay/root/etc/xdg-desktop-portal/umbriel-portals.conf",
    "files/gregos-overlay/root/usr/share/gregos/setup-image.sh",
    "files/gregos-overlay/root/usr/lib/systemd/system/nix.mount",
    "files/gregos-overlay/root/usr/share/gregos/home-manager/home.nix",
    "elements/bluefin/deps.bst",
    "elements/bluefin/system-config-printer.bst",
    "elements/gaming/host-platform.bst",
    "elements/gaming/gamescope-session-steam.bst",
    "elements/gaming/steam-libs-i686.bst",
    "elements/gnome-build-meta.bst",
    "elements/freedesktop-sdk.bst",
    "patches/freedesktop-sdk-dakota",
    "patches/gnome-build-meta",
)

REQUIRED_TEXT = {
    "elements/bluefin/deps.bst": (
        "gregos/userspace-payload.bst",
        "gregos/overlay.bst",
        "freedesktop-sdk.bst:components/noto-fonts.bst",
        "freedesktop-sdk.bst:components/python3-requests.bst",
        "bluefin/uupd.bst",
        "bluefin/cifs-utils.bst",
        "gnome-build-meta.bst:core-deps/system-config-printer.bst",
    ),
    "elements/gaming/host-platform.bst": (
        "freedesktop-sdk.bst:components/steam-devices.bst",
        "gaming/steam-libs-i686.bst",
        "gaming/gamescope-session-steam.bst",
    ),
    "elements/gaming/gamescope-session-steam.bst": (
        "gaming/gamescope-session.bst",
        "Hidden=true",
    ),
    "files/gaming-session/io.projectbluefin.dakota.ReturnToGamingMode.desktop": (
        "NoDisplay=true",
    ),
    "elements/gregos/pinned-boot.bst": (
        "path: files/secure-boot",
        "gregos-secure-boot/dakota-secure-boot",
        "usr/libexec/dakota-secure-boot",
    ),
    "elements/gregos/pinned-boot-nvidia.bst": (
        "path: files/secure-boot",
        "gregos-secure-boot/dakota-secure-boot",
        "usr/libexec/dakota-secure-boot",
    ),
    "files/secure-boot/dakota-secure-boot": (
        "sdboot_reads_boot()",
        "legacy_loader()",
        "repair_legacy_boot()",
    ),
    "files/gregos-overlay/root/usr/share/gregos/setup-image.sh": (
        "bazaar com.ranfdev.DistroShelf",
        "gvim.desktop",
        "gregos-vconsole-migrate.service",
        "gregos-etc-users-merge.service",
        "link_system nix.mount local-fs.target",
        "link_system gregos-nix-graphics.service",
        "gregos-steam-presence-sync.service",
        "gregos-steam-presence-sync.path",
        "gregos-steam-presence-sync.timer",
        "20-zswap.toml",
        "GNOME shell/GDM leftover",
    ),
    "files/gregos-overlay/root/usr/lib/systemd/system/nix.mount": (
        "What=/home/nix",
    ),
    "files/gregos-overlay/root/usr/share/gregos/home-manager/home.nix": (
        "pkgs.steam",
        "gregos-nix-gc",
        "home-manager",
    ),
    "elements/gnome-build-meta.bst": (
        "freedesktop-sdk.bst: freedesktop-sdk.bst",
        "core/meta-gnome-core-shell.bst: core/meta-gnome-core-shell.bst",
        "core-deps/system-config-printer.bst: bluefin/system-config-printer.bst",
        "path: patches/gnome-build-meta",
    ),
    "elements/freedesktop-sdk.bst": (
        "path: patches/freedesktop-sdk-dakota",
    ),
    "elements/bluefin/shell-extensions/custom-command-menu.bst": (
        "xdg-terminal-exec (BlackBox in dakota)",
    ),
    "files/gregos-overlay/root/etc/xdg-desktop-portal/umbriel-portals.conf": (
        "default=umbriel;gtk",
        "org.freedesktop.impl.portal.AppChooser=gnome",
        "org.freedesktop.impl.portal.Settings=gnome",
    ),
    "elements/bluefin/cifs-utils.bst": (
        "project-id: 287",
        "bluefin/talloc.bst",
        "cifs.spnego.conf",
    ),
    "files/gregos-overlay/root/usr/lib/systemd/system/run-media-.mount.d/10-gregos-automount-retry.conf": (
        "StartLimitIntervalSec=0",
    ),
    "files/gregos-overlay/root/usr/lib/systemd/user/xdg-document-portal.service.d/10-gregos-selfheal.conf": (
        "Restart=on-failure",
        "fusermount3 -uz /run/user/%U/doc",
        "StartLimitIntervalSec=0",
    ),
    "files/gregos-overlay/root/usr/libexec/gregos/niri-to-umbriel": (
        "SYSTEM_OPTIONAL_INCLUDES",
    ),
    "files/gregos-overlay/root/usr/libexec/gregos/umbriel-config-seed": (
        "umbriel-config-repair",
    ),
}

FORBIDDEN_TEXT = {
    "elements/bluefin/deps.bst": (
        "bluefin/ghostty.bst",
        "bluefin/zig.bst",
        "bluefin/gtk4-layer-shell.bst",
        "bluefin/gnome-software-shim.bst",
        "gaming/steam-native.bst",
    ),
    "elements/gaming/host-platform.bst": (
        "gaming/steam-native.bst",
    ),
    "files/gregos-overlay/root/usr/share/gregos/setup-image.sh": (
        "disable-module-fwupd",
    ),
    # Ordering this merge after local-fs.target and before systemd-sysusers
    # makes systemd drop home.mount/var.mount/boot-efi.mount from the boot
    # transaction (nix.mount and early config seeds then see read-only /).
    "files/gregos-overlay/root/usr/lib/systemd/system/gregos-etc-users-merge.service": (
        "Before=systemd-sysusers.service",
    ),
}

# Nix/Home Manager and firmware update behavior stays user-controlled: the
# image must not gain an automatic home-manager update unit or a uupd/fwupd
# configuration override from upstream pins.
FORBIDDEN_GLOBS = (
    "files/gregos-overlay/root/etc/uupd/**",
    "files/gregos-overlay/root/usr/lib/systemd/system/*fwupd*.service",
    "files/gregos-overlay/root/usr/lib/systemd/user/*home-manager*update*",
)


def check_image_invariants(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for relative in ABSENT_PATHS:
        if (root / relative).exists():
            errors.append(f"removed upstream path is present again: {relative}")
    for relative in REQUIRED_PATHS:
        if not (root / relative).exists():
            errors.append(f"required fork path is missing: {relative}")
    for relative, needles in REQUIRED_TEXT.items():
        path = root / relative
        if not path.is_file():
            errors.append(f"required fork file is missing: {relative}")
            continue
        text = path.read_text(errors="replace")
        for needle in needles:
            if needle not in text:
                errors.append(f"{relative}: missing fork customization marker {needle!r}")
    for relative, needles in FORBIDDEN_TEXT.items():
        path = root / relative
        if not path.is_file():
            continue
        text = path.read_text(errors="replace")
        for needle in needles:
            if needle in text:
                errors.append(f"{relative}: forbidden upstream/override marker returned {needle!r}")
    for pattern in FORBIDDEN_GLOBS:
        for match in root.glob(pattern):
            errors.append(f"unexpected update override in fork overlay: {match.relative_to(root)}")
    return errors


def main() -> int:
    errors = check_image_invariants()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("gregOS image invariants intact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
