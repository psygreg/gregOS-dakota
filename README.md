# Harpy

Harpy desktop image built as a BuildStream fork of [Bluefin Dakota](https://github.com/projectbluefin/dakota),
using the **Dakota gaming base** (Open Gaming Collective kernel, 32-bit graphics
libraries, gamescope session) with **Umbriel + Noctalia** on top.

- AMD/Intel image: `ghcr.io/psygreg/harpy` (tags `latest`, `stable`, `YYYYMMDD`, short SHA)
- NVIDIA image: `ghcr.io/psygreg/harpy-nvidia` (same tags)
- Server AMD/Intel image: `ghcr.io/psygreg/harpy-server` (same tags)
- Server NVIDIA image: `ghcr.io/psygreg/harpy-server-nvidia` (same tags)
- Weekly build: Tuesdays 04:40 UTC on the self-hosted runner (`self-hosted` tag)
- Weekly upstream refresh: Mondays 04:40 UTC (`.github/workflows/update-sources.yml`)
  advances BuildStream source pins, kernels, core junctions and the pinned
  upstream signed boot-image digests, validates fork invariants, and commits to
  `main` before the Tuesday build
- Switch/install with `bootc` as usual (`sudo bootc switch ghcr.io/psygreg/harpy:latest`).

## What this fork changes relative to Dakota

- **GNOME shell/GDM/control-center removed** via the `gnome-build-meta.bst`
  junction override for `core/meta-gnome-core-shell.bst`. Nautilus,
  gnome-disk-utility, GVFS, glib-networking, the Adwaita icon theme, GNOME OS
  services, portals and oo7 stay.
- **Secrets use oo7**: `greetd` and `login` PAM stacks are password-only with
  `pam_oo7` hooks (mirroring Dakota's `gdm-password`); `oo7-daemon.service` is
  wired into the Umbriel user manager. `system-auth` keeps fingerprint support for
  sudo/polkit.
- **Native Steam is not shipped**: the upstream gaming stack's Valve
  launcher/bootstrap (`/usr/bin/steam`, `/usr/lib/steam`, desktop entry and
  icons) is removed. Install Steam optionally through Home Manager
  (`pkgs.steam` in `home.nix`), Flatpak or Snap. The 32-bit host graphics slice,
  Nix graphics bundles and Valve controller/VR udev rules stay so Nix Steam,
  32-bit games and controllers work. Gaming Mode appears at the login screen
  only while a Steam install is detected (Nix profile, Flatpak, Snap or
  native); Flatpak Steam gets a managed `/usr/local/bin/steam` shim that is
  removed with the app, and the greeter defaults to Umbriel so Gaming Mode is
  never auto-selected.
- **Umbriel + Noctalia** replace GNOME Shell:
  - Umbriel (Terra), plus `xdg-desktop-portal-umbriel` for screen capture,
    screenshots, input capture and global shortcuts
  - Noctalia shell and Noctalia Greeter (Terra)
  - greetd, xorg-x11-server-Xwayland, blackbox-terminal,
    Umbriel-Settings (AppImage extracted into the image), umbriel-resume,
    nwg-look (GTK Settings, with xcur2png for cursor previews)
    (upstream Ghostty and the broken GVim launcher are not shipped;
    Nautilus' "Open in Terminal" opens BlackBox)
  - KDE Connect (daemon, CLI, GUI, Nautilus extension and private Qt/KDE runtime) with the
    Noctalia Phone Connect plugin (`icefish/phone-connect`) bundled and
    enabled by default; its widget ships in the default bar between clipboard
    and network (the control-center tile stays opt-in in Settings), and phone
    file browsing uses `sshfs`
  - Harpy defaults from the old image: `/etc/xdg/umbriel`,
    `/usr/share/harpy/umbriel`, `/usr/share/harpy/noctalia`, `/etc/skel`
    seed configs. Existing users with `~/.config/niri/config.kdl` are
    automatically migrated by `harpy-niri-to-umbriel` (run by
    `harpy-umbriel-config-seed`), which translates the previous niri config
    to `~/.config/umbriel/config.toml` and is also available manually as
    `harpy-niri-to-umbriel`. The translator no longer repeats optional
    `noctalia.toml`/`harpy-display.toml` includes already provided by
    `/etc/xdg/umbriel/config.toml`, and `umbriel-config-repair` rewrites
    existing translated configs that had the duplicate include warning
- **LinuxToys, Nix, Snap** are installed in the image, including:
  - LinuxToys (latest release), its helper scripts, Flatpak/skel defaults and
    its Python `requests` stack from `freedesktop-sdk`
  - Nix (`nix`, `nix-daemon`, `nix-legacy`), persistent `/nix` bind mount
    backed by `/home/nix`, `nix-daemon.service` enabled and
    `nix-daemon.socket` masked, Nix graphics bundles generated at first boot
    from the running Mesa/NVIDIA stack
  - snapd, squashfuse, busybox, `/snap -> var/lib/snapd/snap`, snap mount
    propagation units and tmpfiles
- **Full Noto script coverage**: alongside Noto CJK (Chinese/Japanese/Korean),
  the non-CJK Noto script font set is shipped so Dzongkha/Tibetan, Burmese,
  Indic and other scripts render instead of falling back to DejaVu glyph boxes.
- **Printer Settings app**: `system-config-printer` (Print Settings) ships with
  the CUPS daemon/filters stack and cups-pk-helper instead of upstream's
  stripped library-only helper module for the removed gnome-control-center.
- **Performance/defaults preserved**:
  - laptop lid/power policy, UPower, logind, clamshell service, Umbriel display
    setup, zswap defaults (25%, zstd, shrinker; no removed `zpool` karg)
  - EAC2 kernel arguments from `10-harpy-eac2.toml` + `30-harpy-gaming.toml`;
    `lockdown=integrity` comes from the pinned signed boot layer
  - GTK4 `GSK_RENDERER=gl` (LinuxToys `gtk-bmg-fix`), Flatpak global overrides
  - the Flatpak document portal unit gets `Restart=on-failure`, a stale FUSE
    unmount before restart and no start rate limit, so loss of
    `/run/user/$UID/doc` cannot leave all new Flatpak launches failing with
    `bwrap: Can't find source path .../doc/by-app/...` for the rest of the boot
- **Flatpak preinstall list** (gaming base, 37 → 29 entries):
  - removed: `org.mozilla.firefox`, `io.missioncenter.MissionCenter`,
    `io.github.kolunmi.Bazaar` (`bazaar.preinstall`),
    `com.ranfdev.DistroShelf`, and the six gaming-only entries
    (`com.vysp3r.ProtonPlus`, `com.github.Matoking.protontricks`,
    `com.heroicgameslauncher.hgl`, `com.usebottles.bottles`,
    `io.github.benjamimgois.goverlay`, `net.lutris.Lutris`); `flatpak
    preinstall` sync removes the dropped apps on existing installs
  - added: `net.imput.helium` (Helium Browser, FlatPark, also default handler
    via `/etc/xdg/mimeapps.list`) and `net.nokyan.Resources` (replacing Mission
    Center)
- **Post-install migration**: the old LinuxToys setup script steps are now
  image-owned where possible: Flatpak trimming, flatpak/GTK overrides,
  JetBrainsMono Nerd Font, sloth-bash/alias-list/starship defaults,
  Umbriel-Settings, umbriel-resume, latencydevil, swap/zswap setup and PAM/greeter init no
  longer require opening LinuxToys. Hermes Agent is a 1 GB downloaded AppImage
  and is intentionally not baked into the image; install it with LinuxToys or
  its upstream AppImage when needed.
- **Server variants** (`harpy-server` and
  `harpy-server-nvidia`) keep Umbriel + Noctalia, system-config-printer,
  LinuxToys and Resources but ship only the basic app set (Nautilus,
  GNOME Text Editor, Disks, ChairLift and Helium/Resources Flatpaks; the other
  desktop Flatpak preinstalls are dropped by `setup-image.sh`). They omit
  desktop/documentation-only additions such as `nwg-look`/`xcur2png`,
  wallpapers, offline Bluefin docs, `evolution-ews`, `nautilus-python`,
  `alsa-utils`, `ddcutil`, `gnome-epub-thumbnailer`, user avatars, snapd,
  Umbriel-Settings, umbriel-resume, KDE Connect/Phone Connect and most
  JetBrainsMono Nerd Font weights. They add the
  static Docker Engine (29.10.2) with the compose (v5.8.1) and buildx (v0.39.1)
  CLI plugins alongside podman/distrobox, with `docker.service` and
  `docker.socket` enabled at boot. OpenSSH is enabled and reachable only
  through a dedicated `tailscale` firewalld zone bound to `tailscale0` (the
  default `lax` zone drops `ssh`); the tailscale zone also accepts all traffic
  from loopback and private LAN ranges while keeping `tailscale0` itself
  SSH-only. `harpy-enable-linger` enables systemd
  linger for local users so user services and rootless containers start and
  survive logout without an active login. Build with `just build server` /
  `just build server-nvidia`.

## Secure Boot / EAC2: pinned upstream signed boot layer

The fork does **not** have Bluefin's private signing key
(`files/boot-keys/private/secure-boot.key` is only in Project Bluefin's
`DAKOTA_SECURE_BOOT_KEY` CI secret). Instead, `oci/layers/boot-stack.bst` and
`oci/layers/bluefin-nvidia-boot-stack.bst` are replaced by
`harpy/pinned-boot*.bst`, which install byte-for-byte:

- kernel `vmlinuz`, all in-tree modules and initramfs
- signed NVIDIA modules (NVIDIA variant)
- signed `systemd-boot` and `fwupd` EFI binaries
- `dakota-secure-boot` helper, update unit and public certificate
- `20-lockdown.toml` (`lockdown=integrity`)

The files are extracted at build time from the matching published upstream
images pinned in [`pin/upstream-boot.env`](pin/upstream-boot.env). They are not
committed. `include/boot-layer.yml` still runs `depmod` and verifies the kernel
and every module signature against the pinned Dakota certificate. The fork
overrides only `/usr/libexec/dakota-secure-boot` with the version from
`files/secure-boot/`.

On systems whose `/boot` is a separate ext4 partition (Bluefin/Bazzite GRUB
installs switched to Dakota), systemd-boot cannot read
`/boot/loader/entries`, so the upstream helper installed a `\EFI\dakota`
chain whose menu showed only "Reboot Into Firmware Interface". The patched
helper keeps the existing shim + GRUB firmware entry on that layout and only
enrolls the Dakota MOK key, which lets GRUB verify Dakota's signed kernel.
`dakota-secure-boot update` also removes a chain left by older builds and
restores the `\EFI\BOOT` fallback to the existing GRUB chain. Fresh Dakota
installs (single ESP at `/boot`) keep the signed systemd-boot chain.

**EAC2 status:** upstream's own `dakota-secure-boot check` currently reports
Dakota's key as `WAIT` because Epic has not added `Dakota Secure Boot Signing
Key` to the EAC Linux v2 well-known-key list yet. Pinning the upstream signed
boot layer keeps this image compatible once Epic adds that key, but EAC2
protected games will continue to reject it until then.

The NVIDIA userspace driver (`bluefin-nvidia/nvidia-drivers.bst`) builds only
the userspace installer payload; its kernel modules come from the pinned signed
NVIDIA boot layer, so the versions must stay in sync when bumping the fork base.

## Building

Prerequisites on the host/runner: podman, sudo (passwordless for export,
chunkify and lint), `just`, python3, jq, curl, gcc, ~150+ GB free disk for
chunkify, and network access.

```bash
# 1. Extract the pinned upstream signed boot layer (cached under
#    PERMACACHE_DIR/boot keyed by the pinned digest; a pin change pulls the
#    new ~10 GB image and replaces the cached extraction)
just fetch-boot

# 2. Build the userspace payload (latest stable Fedora container) into
#    files/harpy-payload/root; with PERMACACHE_DIR set, dnf packages and
#    GitHub release/source downloads are reused and updated incrementally
just payload

# 3. Build both images with BuildStream (only Harpy elements rebuild;
#    unchanged upstream elements are fetched from the public read-only caches)
just build

# 4. Export, chunkify and lint (see .github/workflows/build.yml for the exact
#    sequence used by the weekly self-hosted job)
just export default
just export nvidia
just export server
just export server-nvidia
just chunkify localhost/harpy:latest
just chunkify localhost/harpy-nvidia:latest
just chunkify localhost/harpy-server:latest
just chunkify localhost/harpy-server-nvidia:latest
BUILD_IMAGE_NAME=harpy just lint
BUILD_IMAGE_NAME=harpy-nvidia just lint
BUILD_IMAGE_NAME=harpy-server just lint
BUILD_IMAGE_NAME=harpy-server-nvidia just lint

# 5. Offline validation gate
just validate
```

Low-resource builds use [`ci/buildstream.conf`](ci/buildstream.conf) with one
scheduler builder and `max-jobs: 1`; a 4 GB RAM server works with swap, but
expect slow builds. The workflow cleans the exported checkouts, extracted boot
workspace copies, payload root, ownership sidecars, build images and chunkify
scratch after every run. The self-hosted runner keeps its reusable `/permacache`
caches next to the runner compose file (BuildStream cache, rootful Podman image
storage, extracted signed boot roots keyed by digest, and payload dnf/GitHub
asset caches); superseded BuildStream artifact refs/CAS blobs and payload
downloads are pruned automatically, along with old boot-cache entries. Rootful
Podman storage and chunkify/pipeline scratch live under `/permacache`
(`containers/` and `scratch/`) on the runner's data disk so image builds never
fill the build host's small OS SSD. Remove `/permacache` subdirectories only
when you intend a cold rebuild.

## Repository layout

- `elements/harpy/` — static Harpy BuildStream elements:
  - `overlay.bst` (system files, dotfiles, PAM templates, kargs, units)
  - `userspace-payload.bst` (generated payload element)
  - `pinned-boot.bst` / `pinned-boot-nvidia.bst` (pinned signed boot file)
- `files/harpy-overlay/` — committed files installed by `overlay.bst`
  (`setup-image.sh` adapts the composed Dakota layer before `prepare-image`)
- `files/harpy-payload/` — placeholders; `root/` is generated and ignored
- `files/upstream-boot/` — placeholders; `{default,nvidia}/root/` are generated
- `scripts/fetch-upstream-boot.sh` — pins/extracts the signed boot layer
- `scripts/build-userspace-payload.sh` + `scripts/payload-inner.sh` — payload
  builder (Umbriel/Noctalia/greetd/snapd/Nix/LinuxToys/helpers + private closure)
- `pin/upstream-boot.env` — upstream gaming image digests matching this fork
  base commit (upstream `testing` images, signed); refreshed weekly by
  `scripts/update_upstream_boot.py`
- `ci/buildstream.conf` — low-resource BuildStream config
- `.github/workflows/update-sources.yml` — Monday 04:40 UTC upstream source and
  boot-pin refresh, guarded by `scripts/check_image_invariants.py` and
  `just validate` before committing to `main`
- `.github/workflows/build.yml` — weekly self-hosted build/export/chunkify/lint/push

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the dependency and boot-layer
flow, and the upstream Dakota docs in `docs/` for the BuildStream conventions
this fork inherits.
