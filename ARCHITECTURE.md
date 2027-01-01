# Harpy architecture

This repository is a BuildStream fork of `projectbluefin/dakota` at the
upstream `testing` snapshot matching the pinned signed boot image digests in
`pin/upstream-boot.env` (initially upstream image revision 27f9304; the digests
are refreshed weekly by `.github/workflows/update-sources.yml`).

## Image composition

```
oci/bluefin.bst (script)
├── oci/bluefin-base.bst (base OCI, no kernel/modules)
│   ├── oci/layers/bluefin.bst (compose)
│   │   └── oci/layers/bluefin-stack.bst (integration)
│   │       ├── bluefin/deps.bst (stack)
│   │       │   ├── gnome-build-meta.bst:gnomeos-deps/deps.bst
│   │       │   │   └── core/meta-gnome-core-shell.bst override (minimal, no shell/GDM)
│   │       │   ├── gnome-build-meta.bst:core/meta-gnome-core-apps.bst override (nautilus, gnome-disk-utility only)
│   │       │   ├── gaming/deps.bst (Dakota gaming stack)
│   │       │   ├── bluefin-nvidia/nvidia-drivers.bst userspace only (NVIDIA variant)
│   │       │   ├── harpy/userspace-payload.bst (generated local source)
│   │       │   └── harpy/overlay.bst (system_files/dotfiles/PAM/units/kargs)
│   │       └── ...
│   └── oci/chunkah/bluefin.bst ownership sidecar
└── oci/layers/boot.bst (boot layer script + include/boot-layer.yml verification)
    └── oci/layers/boot-stack.bst -> harpy/pinned-boot.bst
        (byte-for-byte upstream signed kernel/modules/initramfs/EFI/cert/lockdown)

oci/bluefin-nvidia.bst
└── oci/layers/bluefin-nvidia-boot.bst
    └── oci/layers/bluefin-nvidia-boot-stack.bst -> harpy/pinned-boot-nvidia.bst
```

The gaming stack ships gamescope, 32-bit host graphics libraries, controller
rules and Gaming Mode scaffolding, but intentionally does not ship Steam:
users install Steam optionally through Home Manager (`pkgs.steam`), Flatpak
or Snap. `harpy-steam-presence-sync` exposes the Gaming Mode login session
only while a Steam install is found and manages the Flatpak Steam shim, and
`gaming-mode` resolves the user's Steam at session start (falling back to
Umbriel if it disappeared); the greeter defaults to Umbriel, so Gaming Mode is
never picked automatically just because it sorts first.
`freedesktop-sdk.bst:components/noto-fonts.bst` is staged alongside GNOME OS'
Noto CJK so non-CJK scripts (Tibetan/Dzongkha, Myanmar/Burmese, Indic, …) have
real glyphs rather than DejaVu boxes.
The Printer Settings app (`system-config-printer`) overrides gnome-build-meta's
stripped library-only helper element so the standalone GUI, desktop entry,
icons, translations and CUPS daemon/filters stack ship with the image.

The boot layer is a separate OCI top layer; `oci/bluefin-base.bst` and
`oci/bluefin-nvidia-base.bst` explicitly forbid `/usr/lib/modules` in the base,
which our populated payload does not violate.

Server variants are explicit elements sharing the same common stacks:
`oci/layers/bluefin-server-stack.bst` adds `harpy/server-deps.bst`
(`harpy/docker.bst`, `harpy/server-config.bst` and `iptables`) and
`oci/os-release-server.bst`; `bluefin-server.bst`, `bluefin-nvidia-server.bst`
and their base elements select the `harpy-server`/`harpy-server-nvidia`
repository names. `harpy/server-config.bst` installs the Tailscale SSH firewall
zone (tailscale0 SSH-only, full access from LAN/loopback), enabled sshd and
user linger; `setup-image.sh` keeps only the basic app/Flatpak set and enables
the Docker units for the server variant. Desktop and server graphs share the
common package stack and build in one BuildStream invocation.

## Why the boot layer is pinned

The upstream key lives only in the `projectbluefin/dakota` repository secret.
The fork reuses the upstream **signed artifacts** from the published signed
gaming images instead of rebuilding/signing the kernel and modules, so
`include/boot-layer.yml` verifies them against the same public certificate. The
NVIDIA kernel modules likewise come from the pinned signed NVIDIA image; our
`nvidia-drivers.bst` only extracts the userspace bundle. Any future change to
the kernel or out-of-tree modules requires re-pinning (or a fork signing key,
which would no longer be EAC2-well-known). `.github/workflows/update-sources.yml`
refreshes the pin weekly with `scripts/update_upstream_boot.py`, which fails
closed unless both upstream variants share the same OCI revision/source labels;
before committing it runs `scripts/check_image_invariants.py` and `just validate`
and rejects any change outside `elements/**` and `pin/upstream-boot.env`, so the
fork overlay, Nix/Home Manager and firmware behavior stay user-controlled.

EAC Linux v2 additionally requires every boot-chain key to be in Epic's
well-known list. As of the pinned upstream build, Dakota's key is still
`WAIT` in upstream `dakota-secure-boot check`; this fork inherits that state.

## Userspace payload

Because the self-hosted target has 4 GB RAM and few cores, and because the
Dakota base has no RPM/dnf, `scripts/build-userspace-payload.sh` assembles the
Harpy-specific userspace in a throwaway latest-stable Fedora container
(`fedora:latest`, refreshed with `podman pull` on every run):

- umbriel (Terra) with xdg-desktop-portal-umbriel, Noctalia + Noctalia Greeter
  (Fedora/Terra), greetd, xorg-x11-server-Xwayland, blackbox-terminal
- snapd, squashfuse, busybox, Nix 2.35
- LinuxToys RPM, umbriel-resume, latencydevil, JetBrainsMono Nerd Font, starship
- sloth-bash defaults and Umbriel-Settings (extracted AppImage)
- private ELF closure at `/usr/lib/harpy/fedora/lib` with patched RPATH,
  excluding glibc, the graphics stack, PAM and systemd/udev so the applications
  use Dakota's running GPU/PAM/session stack

The result is a local-source BuildStream element. No Fedora binaries are
downloaded by BuildStream itself; the workflow builds the payload before
starting BuildStream and the cleanup step removes it after export.

## Runtime setup (`setup-image.sh`)

`bluefin-base.bst` and `bluefin-nvidia-base.bst` run
`/layer/usr/share/harpy/setup-image.sh` before `prepare-image.sh`:

- installs Umbriel/Noctalia dotfiles into `/etc/xdg/umbriel`,
  `/usr/share/harpy` and `/etc/skel`; `etc/xdg-desktop-portal/umbriel-portals.conf`
  overrides the backend list so `AppChooser` and `Settings` come from the GNOME
  portal backend (the FDSDK GTK backend lacks both, which otherwise hides the
  `OpenURI` and `Settings` portals entirely); `harpy-umbriel-config-seed` seeds
  existing homes and translates existing `~/.config/niri/config.kdl` files
  through `harpy-niri-to-umbriel` so users switching from the previous niri
  image keep their layout, keybinds and rules
- installs password-only `greetd` and `login` PAM stacks with `pam_oo7`
- enables Harpy/Nix/Snap/greetd/oo7 units via image-owned `/etc` symlinks;
  `harpy-etc-users-merge.service` appends service accounts missing from
  `/etc` after a bootc switch from another image (bootc preserves modified
  `/etc/passwd`/`/etc/group`), ordered after `ostree-remount.service` and
  `local-fs.target` and before tmpfiles/sysinit and the early units that
  resolve those accounts (timesyncd, oomd, resolved, networkd, journalctl
  sockets; never before `systemd-sysusers.service`, which runs ahead of the
  early mount chain and would form an ordering cycle dropping
  `home.mount`/`var.mount`); it drops a marker rule under `/run/udev/rules.d` and
  reloads/retriggers udev so device nodes get the service groups (udevd
  resolves `GROUP=` at rule parse time and keeps its ruleset unless a rule
  file changes). `60-harpy-drm-permissions.rules` sets renderD* `MODE=0666`
  without a group token so GPU render nodes stay usable even if the merge is
  skipped or runs late. `harpy-vconsole-migrate.service` moves a
  machine-local `vconsole.keymap=` kernel argument into `/etc/vconsole.conf`
  and out of the BLS entries, because the pinned upstream initramfs ships
  only `us.map.gz` and fails in the initrd for any other cmdline keymap; and
  `/usr/lib64/security` is linked to the multiarch PAM module directory for
  Fedora-built payload binaries
- `bluefin/deps.bst` stages `freedesktop-sdk.bst:components/python3-requests.bst`
  so LinuxToys imports `requests` with the image's `/usr/bin/python3`
- `/media` is a relative symlink to `/run/media` (Fedora Atomic's layout) because
  the composefs root is read-only: `fstab`/udisks mount points under `/media`
  resolve into the writable tmpfs that bootc's `10-bootc.conf` tmpfiles rule
  recreates each boot (`/run/media` itself is not image content). SMB/CIFS
  mounts get `mount.cifs`, `cifs.upcall` and the `request-key.d` rule from
  `bluefin/cifs-utils.bst` (with `bluefin/talloc.bst`), because util-linux
  delegates `cifs` mounts to `mount.cifs`; `run-media-.mount.d` disables the
  mount-unit start limit so an automount that fails while Tailscale/network is
  still coming up retries on the next open instead of staying failed for the
  rest of the boot
- `bluefin-var-home-compat-links.service` mirrors top-level `/home` entries as
  `/var/home/<name>` symlinks when `/home` is an independent filesystem, so
  legacy `/var/home` paths from Fedora Atomic installs keep resolving without
  replacing the bootc-managed `/var/home` directory; it no-ops when `/home`
  and `/var/home` are the same bind-mounted directory
- the persistent Nix store is bind-mounted at `/nix` from `/home/nix` (works
  both with an fstab `/home` subvolume and the upstream `/var/home` bind);
  masks `nix-daemon.socket`, configures Nix include/cert vars and `/etc/zoneinfo`
- rewrites the Fedora noctalia-greeter tmpfiles/PAM conflict, sets `/snap`
  symlink and snap-confine setuid fallback
- removes the base `20-zswap.toml` karg; our `20-harpy-zswap.toml` sets zswap
  without the removed kernel 7.x `zpool` parameter
- `xdg-document-portal.service` exits by design (status 21) when its FUSE mount
  at `/run/user/$UID/doc` disappears; the shipped unit has no `Restart=`, so a
  single unmount makes every newly launched Flatpak fail at bwrap setup with
  `Can't find source path .../doc/by-app/<app-id>` while already-running apps
  keep working. A user-unit drop-in restarts the portal, lazily unmounts the
  stale FUSE mount before start and disables the start limit so it self-heals
  without a reboot
- `niri-to-umbriel` omits per-user optional includes already supplied by
  `/etc/xdg/umbriel/config.toml` when the translated config includes that file
  (otherwise Umbriel reports an include cycle/duplicate for
  `~/.config/umbriel/noctalia.toml`); `umbriel-config-repair` removes the
  duplicate entries from configs written by earlier images during
  `harpy-umbriel-config-seed`
- removes the unwanted Flatpak preinstall files (Firefox, Mission Center,
  Bazaar, DistroShelf and the gaming-only entries; `flatpak preinstall` sync
  uninstalls dropped apps on existing systems) and leaves the Helium/Resources
  declarations installed by `overlay.bst`; drops the broken upstream
  `gvim.desktop` launcher, and the overlay's `console-shim` serves Nautilus'
  `org.gnome.Console.Open` with BlackBox
- refuses to finish if GNOME shell or GDM leaked back in

## BuildStream cache and CI

`project.conf` keeps the upstream project name, options, junctions and
read-only artifact/source servers, so unchanged upstream elements resolve from
the public Bluefin/GBM/FDSDK caches. Custom elements are in
`elements/harpy/`. `.github/workflows/build.yml` runs on `[self-hosted]` on
the Tuesday schedule, uses `ci/buildstream.conf` (one builder, one job per
element, no build trees), builds the desktop and server variants for AMD/Intel
and NVIDIA in one session, exports them, chunkifies and lints sequentially,
pushes to GHCR, optionally signs with Cosign when `SIGNING_SECRET` exists, and
always cleans up transient outputs and local build images.

The runner is an unprivileged container on rootless Docker, so the workflow
launches a privileged sibling builder through the mounted Docker socket.
`/permacache` (bind-mounted from `./permacache` next to the runner compose
file) persists across runs:

- `permacache/buildstream` — BuildStream CAS, artifacts and source repositories;
  pre-pull and build only fetch additions/changes from upstream. After every
  build the prune step keeps only artifact refs for the current default and
  NVIDIA graphs, preserves all source metadata, and deletes stale artifact refs
  plus CAS blobs unreachable from the kept refs.
- `permacache/containers` — rootful Podman storage for the builder (reuses the
  bst2 and Fedora payload images; build images are pruned after each run).
- `permacache/scratch` — transient chunkify and pipeline scratch, cleaned after
  each run.
- `permacache/boot/<variant>/<key>` — extracted upstream signed boot roots keyed
  by pinned image digest; when a pin is unchanged the script restores from this
  cache instead of pulling the ~10 GB image, and when a pin changes it updates
  the cache and removes the old entry.
- `permacache/payload` — Fedora dnf/libdnf5 package and metadata caches plus
  cached GitHub release/source downloads keyed by release URL or commit SHA, so
  payload rebuilds reuse downloads and pick up upstream updates when versions
  or branch commits change. Downloads used by the current payload run are
  tracked in an active list; superseded downloads are deleted automatically
  after a successful payload build.

`/permacache` lives on the runner's data disk. The workflow mounts its
`containers/` and `scratch/` subdirectories into the builder as
`/var/lib/containers` and `/var/tmp`, keeping image layers, overlay copy-ups and
OCI output off the build host's small OS SSD.
