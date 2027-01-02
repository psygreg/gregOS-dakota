#!/bin/bash
# Harpy image setup: runs against the composed Dakota layer before
# prepare-image.sh processes sysusers/locale/dconf. It adapts the upstream
# signed base to the Harpy desktop and runtime contract.
set -euo pipefail

ROOT="${1:-/layer}"
VARIANT="${2:-default}"

die() { echo "harpy-setup: $*" >&2; exit 1; }

[[ -d "$ROOT/etc" ]] || die "missing root at $ROOT"

# --- Umbriel + Noctalia configuration --------------------------------------
install -d "$ROOT/etc/xdg/umbriel" "$ROOT/usr/share/harpy/umbriel" \
    "$ROOT/usr/share/harpy/noctalia" \
    "$ROOT/etc/skel/.config/umbriel" "$ROOT/etc/skel/.config/noctalia"
install -m 0644 "$ROOT/usr/share/harpy/dotfiles/umbriel/config.toml" \
    "$ROOT/etc/xdg/umbriel/config.toml"
install -m 0644 "$ROOT/usr/share/harpy/dotfiles/umbriel/config.toml" \
    "$ROOT/usr/share/harpy/umbriel/config.toml"
install -m 0644 "$ROOT/usr/share/harpy/dotfiles/umbriel/noctalia.toml" \
    "$ROOT/usr/share/harpy/umbriel/noctalia.toml"
cp -a "$ROOT/usr/share/harpy/dotfiles/noctalia/." "$ROOT/usr/share/harpy/noctalia/"
install -d "$ROOT/usr/share/harpy/gnupg"
install -m 0644 "$ROOT/usr/share/harpy/dotfiles/gnupg/common.conf" \
    "$ROOT/usr/share/harpy/gnupg/common.conf"
install -d -m 0700 "$ROOT/etc/skel/.gnupg"
install -m 0644 "$ROOT/usr/share/harpy/dotfiles/gnupg/common.conf" \
    "$ROOT/etc/skel/.gnupg/common.conf"
install -m 0644 "$ROOT/usr/share/harpy/umbriel/defaults/config.toml" \
    "$ROOT/etc/skel/.config/umbriel/config.toml"
install -m 0644 "$ROOT/usr/share/harpy/dotfiles/umbriel/noctalia.toml" \
    "$ROOT/etc/skel/.config/umbriel/noctalia.toml"
cp -a "$ROOT/usr/share/harpy/dotfiles/noctalia/." \
    "$ROOT/etc/skel/.config/noctalia/"

# --- PAM: greetd and login stay password-only; oo7 unlocks secrets ---------
install -d "$ROOT/etc/pam.d"
install -m 0644 "$ROOT/usr/share/harpy/pam/greetd" "$ROOT/etc/pam.d/greetd"
install -m 0644 "$ROOT/usr/share/harpy/pam/login" "$ROOT/etc/pam.d/login"

# --- enable the Harpy units (image-owned symlinks) ------------------------
link_system() {
    local unit="$1" target="$2" name
    name="$(basename "$unit")"
    [[ -e "$ROOT/usr/lib/systemd/system/$unit" ]] || return 0
    install -d "$ROOT/etc/systemd/system/${target}.wants"
    ln -sfn "/usr/lib/systemd/system/${unit}" \
        "$ROOT/etc/systemd/system/${target}.wants/${name}"
}
link_user() {
    local unit="$1" target="$2" name
    name="$(basename "$unit")"
    [[ -e "$ROOT/usr/lib/systemd/user/$unit" ]] || return 0
    install -d "$ROOT/etc/systemd/user/${target}.wants"
    ln -sfn "/usr/lib/systemd/user/${unit}" \
        "$ROOT/etc/systemd/user/${target}.wants/${name}"
}

# Display manager: greetd replaces GDM.
rm -f "$ROOT/etc/systemd/system/display-manager.service"
ln -sfn /usr/lib/systemd/system/greetd.service \
    "$ROOT/etc/systemd/system/display-manager.service"
rm -f "$ROOT/etc/systemd/system/graphical.target.wants/gdm.service" \
    "$ROOT/etc/systemd/system/multi-user.target.wants/gdm.service"

link_system greetd.service multi-user.target
link_system harpy-etc-users-merge.service sysinit.target
link_system harpy-vconsole-migrate.service sysinit.target
link_system harpy-bls-title-sync.service sysinit.target
link_system harpy-umbriel-config-seed.service graphical.target
if [[ -e "$ROOT/usr/share/wayland-sessions/gamescope-session-steam.desktop" ]]; then
    link_system harpy-steam-presence-sync.service multi-user.target
    link_system harpy-steam-presence-sync.path multi-user.target
    link_system harpy-steam-presence-sync.timer timers.target
fi
link_system harpy-gnupg-config-seed.service multi-user.target
link_system harpy-zswap-setup.service sysinit.target
link_system harpy-swap-manager.service multi-user.target
link_system harpy-kargs-apply.timer timers.target
if [[ "$VARIANT" != server* ]]; then
    link_system snapd.socket sockets.target
    link_system var-lib-snapd-snap.mount local-fs.target
    link_system var-snap.mount local-fs.target
fi
link_system nix.mount local-fs.target
link_system harpy-nix-store.service sysinit.target
link_system harpy-nix-graphics.service multi-user.target
link_system nix-daemon.service multi-user.target
link_system podman.socket sockets.target

# The payload ships Fedora's tmpfiles/PAM for noctalia-greeter, which declares
# /var/lib/noctalia-greeter owned by the Fedora 'greetd' account. Harpy runs
# the greeter as its own 'greeter' account (system_files tmpfiles + sysusers),
# so drop the conflicting vendor copies; /etc/pam.d/greetd is Harpy-owned.
rm -f "$ROOT/usr/lib/tmpfiles.d/noctalia-greeter.conf" \
    "$ROOT/usr/lib/pam.d/greetd"

# --- Docker: server variants only --------------------------------------------
# The daemon and its socket are enabled by default so `docker` works after
# boot. containerd is pulled in by docker.service's Wants=.
if [[ "$VARIANT" == server* ]]; then
    link_system containerd.service multi-user.target
    link_system docker.socket sockets.target
    link_system docker.service multi-user.target
fi

link_user harpy-trash-cleanup.timer timers.target
link_user harpy-clamshell.service umbriel-session.target
# oo7 is the Secret Service provider on Dakota; Umbriel does not go through
# gnome-session.target, so start the daemon with the user manager.
link_user oo7-daemon.service default.target

# nix-daemon.service owns the socket; the socket unit would run in the wrong
# domain and fail to bind inside /nix.
rm -f "$ROOT/etc/systemd/system/sockets.target.wants/nix-daemon.socket"
ln -sfn /dev/null "$ROOT/etc/systemd/system/nix-daemon.socket"

# greetd and other Fedora-built binaries may look for PAM modules under
# /usr/lib64/security. Dakota keeps the modules in the multiarch directory;
# expose the standard Fedora path as a compatibility symlink.
if [[ -d "$ROOT/usr/lib/x86_64-linux-gnu/security" \
      && ! -e "$ROOT/usr/lib64/security" && ! -L "$ROOT/usr/lib64/security" ]]; then
    ln -s ../lib/x86_64-linux-gnu/security "$ROOT/usr/lib64/security"
fi

# --- keyboard/vconsole compatibility -----------------------------------------
# Fedora/Bazzite hosts often use KEYMAP=br in /etc/vconsole.conf. The FDSDK
# keymap set ships br-abnt2.map.gz but no plain "br" alias, so vconsole setup
# fails on switched hosts. Add the standard ABNT2 alias without touching the
# user's vconsole.conf. Machines whose BLS entry also carries a machine-local
# vconsole.keymap= karg (set by the old installer) are migrated by
# harpy-vconsole-migrate.service: the pinned upstream initrd ships only
# us.map.gz, so the real root's /etc/vconsole.conf must be the source of truth.
keymap_dir="$ROOT/usr/share/keymaps/i386/qwerty"
if [[ -e "$keymap_dir/br-abnt2.map.gz" && ! -e "$keymap_dir/br.map.gz" ]]; then
    ln -s br-abnt2.map.gz "$keymap_dir/br.map.gz"
fi

# --- Nix layout -------------------------------------------------------------
install -d "$ROOT/nix"
if [[ -f "$ROOT/etc/nix/nix.conf" ]] \
    && ! grep -q '^include[[:space:]]\+nix\.custom\.conf$' "$ROOT/etc/nix/nix.conf"; then
    printf '%s\n' 'include nix.custom.conf' >> "$ROOT/etc/nix/nix.conf"
fi
for env_line in \
    'NIX_SSL_CERT_FILE=/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem' \
    'NIXPKGS_ALLOW_UNFREE=1'; do
    key="${env_line%%=*}"
    if ! grep -q "^${key}=" "$ROOT/etc/environment" 2>/dev/null; then
        printf '%s\n' "$env_line" >> "$ROOT/etc/environment"
    fi
done
if [[ ! -L "$ROOT/etc/zoneinfo" ]]; then
    rm -rf "$ROOT/etc/zoneinfo"
    ln -s /usr/share/zoneinfo "$ROOT/etc/zoneinfo"
fi
rm -f "$ROOT/usr/lib/environment.d/10-harpy-nix-vulkan.conf"

# --- Snap classic support ----------------------------------------------------
if [[ "$VARIANT" != server* ]]; then
    install -d "$ROOT/var/lib/snapd"
    rm -rf "$ROOT/snap"
    ln -sfn var/lib/snapd/snap "$ROOT/snap"
    # BuildStream does not carry file capabilities through the local payload;
    # upstream snap-confine accepts a setuid-root installation as well.
    if [[ -e "$ROOT/usr/libexec/snapd/snap-confine" ]]; then
        chmod 4755 "$ROOT/usr/libexec/snapd/snap-confine"
    fi
    # New accounts get the bundled Phone Connect plugin from /etc/skel; the
    # seed service links existing homes to the same image path.
    if [[ -d "$ROOT/usr/share/harpy/noctalia-plugins/phone-connect" ]]; then
        install -d "$ROOT/etc/skel/.local/share/noctalia/plugins"
        ln -sfn /usr/share/harpy/noctalia-plugins/phone-connect \
            "$ROOT/etc/skel/.local/share/noctalia/plugins/phone-connect"
    fi
fi

# --- Server-only trims ------------------------------------------------------
# The payload is shared with desktop images; drop desktop-only parts here so
# server images stay lighter. Flatpak apps and the basic desktop stack remain.
if [[ "$VARIANT" == server* ]]; then
    # Umbriel settings app and session resume are desktop conveniences; keep
    # Umbriel/Noctalia themselves.
    rm -rf "$ROOT/usr/lib/harpy/umbriel-settings" \
        "$ROOT/usr/share/harpy/snap"
    rm -f "$ROOT/usr/bin/umbriel-settings" \
        "$ROOT/usr/bin/umbriel-resume" \
        "$ROOT/usr/share/applications/umbriel-settings.desktop"
    find "$ROOT/usr/share/icons" -type f -name 'umbriel-settings.png' \
        -delete 2>/dev/null || true

    # Snap packaging is desktop-GUI oriented; remove the daemon, helpers and
    # integration files from server images.
    rm -rf "$ROOT/usr/libexec/snapd" "$ROOT/usr/share/snapd" \
        "$ROOT/var/lib/snapd" "$ROOT/snap"
    rm -f \
        "$ROOT/usr/bin/snap" "$ROOT/usr/bin/snapctl" \
        "$ROOT/usr/lib/systemd/system/snapd.apparmor.service" \
        "$ROOT/usr/lib/systemd/system/snapd.mounts-pre.target" \
        "$ROOT/usr/lib/systemd/system/snapd.mounts.target" \
        "$ROOT/usr/lib/systemd/system/snapd.seeded.service" \
        "$ROOT/usr/lib/systemd/system/snapd.service" \
        "$ROOT/usr/lib/systemd/system/snapd.socket" \
        "$ROOT/usr/lib/systemd/system/var-lib-snapd-snap.mount" \
        "$ROOT/usr/lib/systemd/system/var-snap.mount" \
        "$ROOT/usr/lib/systemd/user/snapd.session-agent.service" \
        "$ROOT/usr/lib/systemd/user/snapd.session-agent.socket" \
        "$ROOT/usr/lib/systemd/system-generators/snapd-generator" \
        "$ROOT/usr/lib/systemd/system-environment-generators/snapd-env-generator" \
        "$ROOT/usr/lib/tmpfiles.d/snapd.conf" \
        "$ROOT/usr/lib/tmpfiles.d/harpy-snapd.conf" \
        "$ROOT/usr/lib/dracut/dracut.conf.d/50-snapd.conf" \
        "$ROOT/usr/lib/environment.d/990-snapd.conf" \
        "$ROOT/usr/share/applications/io.snapcraft.SessionAgent.desktop" \
        "$ROOT/usr/share/applications/snap-handle-link.desktop" \
        "$ROOT/usr/share/polkit-1/actions/io.snapcraft.snapd.policy" \
        "$ROOT/usr/share/bash-completion/completions/snap" \
        "$ROOT/usr/share/zsh/site-functions/_snap" \
        "$ROOT/usr/share/fish/vendor_conf.d/snapd.fish" \
        "$ROOT/usr/share/dbus-1/services/io.snapcraft.Launcher.service" \
        "$ROOT/usr/share/dbus-1/services/io.snapcraft.SessionAgent.service" \
        "$ROOT/usr/share/dbus-1/services/io.snapcraft.Settings.service" \
        "$ROOT/usr/share/dbus-1/session.d/snapd.session-services.conf" \
        "$ROOT/usr/share/dbus-1/system.d/snapd.system-services.conf"
    find "$ROOT/etc/systemd/system" "$ROOT/usr/lib/systemd/system" \
        -maxdepth 2 -type l -lname '*snapd*' -delete 2>/dev/null || true

    # KDE Connect (kde-connect / kdeconnectd) and the bundled Noctalia Phone
    # Connect plugin are desktop-only. The shared payload installs them for the
    # GUI variants; drop the daemons, apps, plugin and Qt/KDE runtime from
    # servers.
    rm -rf "$ROOT/usr/share/harpy/noctalia-plugins" \
        "$ROOT/usr/lib64/qt6" \
        "$ROOT/usr/share/qt6" \
        "$ROOT/usr/share/kdeconnect" \
        "$ROOT/usr/share/knotifications6" \
        "$ROOT/usr/libexec/kf6"
    rm -f "$ROOT/usr/share/harpy/noctalia/16-harpy-phone-connect.toml" \
        "$ROOT/etc/skel/.config/noctalia/16-harpy-phone-connect.toml" \
        "$ROOT/etc/skel/.local/share/noctalia/plugins/phone-connect" \
        "$ROOT"/usr/bin/kdeconnect* \
        "$ROOT/usr/bin/sshfs" "$ROOT/usr/bin/mount.sshfs" \
        "$ROOT/usr/bin/mount.fuse.sshfs" \
        "$ROOT"/usr/share/applications/org.kde.kdeconnect*.desktop \
        "$ROOT/usr/share/dbus-1/services/org.kde.kdeconnect.service" \
        "$ROOT/usr/share/contractor/kdeconnect.contract" \
        "$ROOT/usr/share/nautilus-python/extensions/kdeconnect-share.py" \
        "$ROOT/usr/share/Thunar/sendto/kdeconnect-thunar.desktop" \
        "$ROOT/usr/share/deepin/dde-file-manager/oem-menuextensions/kdeconnect-dde.desktop" \
        "$ROOT/usr/lib/udev/rules.d/40-kdeconnect-uinput.rules" \
        "$ROOT/etc/xdg/autostart/org.kde.kdeconnect.daemon.desktop" \
        "$ROOT"/usr/share/icons/hicolor/scalable/apps/kdeconnect*.svg
    find "$ROOT/usr/lib/harpy/fedora/lib" -maxdepth 1 \( -type f -o -type l \) \( \
        -name 'libKF6*' -o -name 'libQt6*' -o -name 'libKirigami*' \
        -o -name 'libkdeconnectcore*' -o -name 'libqca-qt6*' \
        -o -name 'libKWindowSystem*' \) -delete

    # Keep the four standard styles of each JetBrainsMono Nerd Font family
    # instead of all 16 weights (96 files, ~233 MiB down to 12 files, ~30 MiB).
    font_dir="$ROOT/usr/share/fonts/JetBrainsMonoNerdFont"
    if [[ -d "$font_dir" ]]; then
        find "$font_dir" -maxdepth 1 -type f \
            ! -name '*-Regular.ttf' ! -name '*-Bold.ttf' \
            ! -name '*-Italic.ttf' ! -name '*-BoldItalic.ttf' \
            -delete
    fi
fi

# --- kargs / zswap -----------------------------------------------------------
# The pinned upstream boot layer provides lockdown=integrity in
# 20-lockdown.toml. Drop the base zswap karg so only Harpy' file sets values.
rm -f "$ROOT/usr/lib/bootc/kargs.d/20-zswap.toml"

# --- Flatpak preinstall list -------------------------------------------------
# Replace Firefox with Helium (FlatPark) and Mission Center with Resources
# (both declarations are installed by the overlay). Drop Bazaar and
# DistroShelf and the gaming-only launchers/tools; LinuxToys' postinstall no
# longer needs to remove them. Flatpak's `preinstall` sync removes apps whose
# declaration disappeared from the image (common's bazaar file is named
# bazaar.preinstall, not by app ID).
for app in \
    org.mozilla.firefox io.missioncenter.MissionCenter \
    bazaar com.ranfdev.DistroShelf \
    com.github.Matoking.protontricks com.heroicgameslauncher.hgl \
    com.usebottles.bottles com.vysp3r.ProtonPlus \
    io.github.benjamimgois.goverlay net.lutris.Lutris; do
    rm -f "$ROOT/usr/share/flatpak/preinstall.d/${app}.preinstall"
done

# Server variants keep only the basic desktop app set: Nautilus (native),
# GNOME Text Editor (Flatpak), Disks (native), Resources and Helium (Flatpaks),
# the Nautilus previewer, GTK3 adw themes, and the ChairLift control center
# installed from common's Homebrew Brewfile. Everything else in the shared
# Flatpak preinstall list is desktop-only.
if [[ "$VARIANT" == server* ]] && [[ -d "$ROOT/usr/share/flatpak/preinstall.d" ]]; then
    server_keep=(
        net.imput.helium
        net.nokyan.Resources
        org.gnome.TextEditor
        org.gnome.NautilusPreviewer
        org.gtk.Gtk3theme.adw-gtk3
        org.gtk.Gtk3theme.adw-gtk3-dark
    )
    for preinstall in "$ROOT"/usr/share/flatpak/preinstall.d/*.preinstall; do
        [[ -e "$preinstall" ]] || continue
        app="$(basename "$preinstall" .preinstall)"
        keep=0
        for allowed in "${server_keep[@]}"; do
            if [[ "$app" == "$allowed" ]]; then
                keep=1
                break
            fi
        done
        if [[ "$keep" == 0 ]]; then
            rm -f "$preinstall"
        fi
    done
fi

# --- remove unwanted upstream desktop entries -------------------------------
# FDSDK vim is built without a GUI and its patch hides vim.desktop, but the
# source still installs gvim.desktop and GVim icons; drop the broken launcher.
rm -f "$ROOT/usr/share/applications/gvim.desktop" \
    "$ROOT/usr/share/icons/hicolor/48x48/apps/gvim.png" \
    "$ROOT/usr/share/icons/locolor/16x16/apps/gvim.png" \
    "$ROOT/usr/share/icons/locolor/32x32/apps/gvim.png"

# --- sloth-bash + starship files for new users ------------------------------
if [[ -d "$ROOT/usr/share/harpy/skel" ]]; then
    install -d "$ROOT/etc/skel/.config"
    for f in .sloth-bash .alias-list; do
        [[ -f "$ROOT/usr/share/harpy/skel/${f#.}" ]] \
            && install -m 0644 "$ROOT/usr/share/harpy/skel/${f#.}" "$ROOT/etc/skel/$f"
    done
    if [[ -f "$ROOT/usr/share/harpy/skel/starship.toml" ]]; then
        install -m 0644 "$ROOT/usr/share/harpy/skel/starship.toml" \
            "$ROOT/etc/skel/.config/starship.toml"
    fi
    if [[ -f "$ROOT/etc/skel/.sloth-bash" ]]; then
        if [[ -f "$ROOT/etc/skel/.bashrc" ]]; then
            grep -q 'source ~/.sloth-bash' "$ROOT/etc/skel/.bashrc" \
                || printf '%s\n' 'source ~/.sloth-bash' >> "$ROOT/etc/skel/.bashrc"
        else
            printf '%s\n' 'source ~/.sloth-bash' > "$ROOT/etc/skel/.bashrc"
        fi
        if [[ -f "$ROOT/etc/skel/.bashrc" ]] \
            && ! grep -q 'starship init bash' "$ROOT/etc/skel/.bashrc" \
            && [[ -x "$ROOT/usr/bin/starship" ]]; then
            printf '%s\n' 'command -v starship >/dev/null && eval "$(starship init bash)"' \
                >> "$ROOT/etc/skel/.bashrc"
        fi
    fi
fi

# --- fastfetch: Harpy logo instead of Bluefin's dinosaurs -------------------
# common installs /etc/ublue-os/fastfetch.json pointing at bluefin-logos.
# ublue-fastfetch only passes --logo when shuffle-logo is true; the directory
# holds one Braille-silhouette logo using the terminal's default foreground,
# so it reads white on dark terminals and black on light ones. Keep the two
# source PNGs (files/harpy-branding/harpy_{b,w}.png) in sync when regenerating
# the Braille art. The global config also gives a bare `fastfetch` invocation
# the same logo, since the ublue-fastfetch alias is only loaded by login shells.
install -d "$ROOT/etc/ublue-os"
cat > "$ROOT/etc/ublue-os/fastfetch.json" <<'EOF'
{
  "logo-directory": "/usr/share/harpy/logos",
  "shuffle-logo": true
}
EOF

# --- ensure GNOME shell/GDM are absent --------------------------------------
for leftover in \
    "$ROOT/usr/bin/gnome-shell" "$ROOT/usr/bin/gdm" \
    "$ROOT/usr/lib/systemd/system/gdm.service"; do
    [[ -e "$leftover" ]] && die "GNOME shell/GDM leftover: ${leftover#$ROOT}"
done

echo "harpy-setup: configured ${VARIANT} image root at ${ROOT}"
