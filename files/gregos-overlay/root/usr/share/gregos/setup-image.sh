#!/bin/bash
# gregOS image setup: runs against the composed Dakota layer before
# prepare-image.sh processes sysusers/locale/dconf. It adapts the upstream
# signed base to the gregOS desktop and runtime contract.
set -euo pipefail

ROOT="${1:-/layer}"
VARIANT="${2:-default}"

die() { echo "gregos-setup: $*" >&2; exit 1; }

[[ -d "$ROOT/etc" ]] || die "missing root at $ROOT"

# --- Umbriel + Noctalia configuration --------------------------------------
install -d "$ROOT/etc/xdg/umbriel" "$ROOT/usr/share/gregos/umbriel" \
    "$ROOT/usr/share/gregos/noctalia" \
    "$ROOT/etc/skel/.config/umbriel" "$ROOT/etc/skel/.config/noctalia"
install -m 0644 "$ROOT/usr/share/gregos/dotfiles/umbriel/config.toml" \
    "$ROOT/etc/xdg/umbriel/config.toml"
install -m 0644 "$ROOT/usr/share/gregos/dotfiles/umbriel/config.toml" \
    "$ROOT/usr/share/gregos/umbriel/config.toml"
install -m 0644 "$ROOT/usr/share/gregos/dotfiles/umbriel/noctalia.toml" \
    "$ROOT/usr/share/gregos/umbriel/noctalia.toml"
cp -a "$ROOT/usr/share/gregos/dotfiles/noctalia/." "$ROOT/usr/share/gregos/noctalia/"
install -d "$ROOT/usr/share/gregos/gnupg"
install -m 0644 "$ROOT/usr/share/gregos/dotfiles/gnupg/common.conf" \
    "$ROOT/usr/share/gregos/gnupg/common.conf"
install -d -m 0700 "$ROOT/etc/skel/.gnupg"
install -m 0644 "$ROOT/usr/share/gregos/dotfiles/gnupg/common.conf" \
    "$ROOT/etc/skel/.gnupg/common.conf"
install -m 0644 "$ROOT/usr/share/gregos/umbriel/defaults/config.toml" \
    "$ROOT/etc/skel/.config/umbriel/config.toml"
install -m 0644 "$ROOT/usr/share/gregos/dotfiles/umbriel/noctalia.toml" \
    "$ROOT/etc/skel/.config/umbriel/noctalia.toml"
cp -a "$ROOT/usr/share/gregos/dotfiles/noctalia/." \
    "$ROOT/etc/skel/.config/noctalia/"

# --- PAM: greetd and login stay password-only; oo7 unlocks secrets ---------
install -d "$ROOT/etc/pam.d"
install -m 0644 "$ROOT/usr/share/gregos/pam/greetd" "$ROOT/etc/pam.d/greetd"
install -m 0644 "$ROOT/usr/share/gregos/pam/login" "$ROOT/etc/pam.d/login"

# --- enable the gregOS units (image-owned symlinks) ------------------------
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
link_system gregos-etc-users-merge.service sysinit.target
link_system gregos-vconsole-migrate.service sysinit.target
link_system gregos-umbriel-config-seed.service graphical.target
if [[ -e "$ROOT/usr/share/wayland-sessions/gamescope-session-steam.desktop" ]]; then
    link_system gregos-steam-presence-sync.service multi-user.target
    link_system gregos-steam-presence-sync.path multi-user.target
    link_system gregos-steam-presence-sync.timer timers.target
fi
link_system gregos-gnupg-config-seed.service multi-user.target
link_system gregos-zswap-setup.service sysinit.target
link_system gregos-kargs-apply.timer timers.target
link_system snapd.socket sockets.target
link_system var-lib-snapd-snap.mount local-fs.target
link_system var-snap.mount local-fs.target
link_system nix.mount local-fs.target
link_system gregos-nix-store.service sysinit.target
link_system gregos-nix-graphics.service multi-user.target
link_system nix-daemon.service multi-user.target
link_system podman.socket sockets.target

# The payload ships Fedora's tmpfiles/PAM for noctalia-greeter, which declares
# /var/lib/noctalia-greeter owned by the Fedora 'greetd' account. gregOS runs
# the greeter as its own 'greeter' account (system_files tmpfiles + sysusers),
# so drop the conflicting vendor copies; /etc/pam.d/greetd is gregOS-owned.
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

link_user gregos-trash-cleanup.timer timers.target
link_user gregos-clamshell.service umbriel-session.target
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
# gregos-vconsole-migrate.service: the pinned upstream initrd ships only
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
rm -f "$ROOT/usr/lib/environment.d/10-gregos-nix-vulkan.conf"

# --- Snap classic support ----------------------------------------------------
install -d "$ROOT/var/lib/snapd"
rm -rf "$ROOT/snap"
ln -sfn var/lib/snapd/snap "$ROOT/snap"
# BuildStream does not carry file capabilities through the local payload;
# upstream snap-confine accepts a setuid-root installation as well.
if [[ -e "$ROOT/usr/libexec/snapd/snap-confine" ]]; then
    chmod 4755 "$ROOT/usr/libexec/snapd/snap-confine"
fi

# --- kargs / zswap -----------------------------------------------------------
# The pinned upstream boot layer provides lockdown=integrity in
# 20-lockdown.toml. Drop the base zswap karg so only gregOS' file sets values.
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
if [[ -d "$ROOT/usr/share/gregos/skel" ]]; then
    install -d "$ROOT/etc/skel/.config"
    for f in .sloth-bash .alias-list; do
        [[ -f "$ROOT/usr/share/gregos/skel/${f#.}" ]] \
            && install -m 0644 "$ROOT/usr/share/gregos/skel/${f#.}" "$ROOT/etc/skel/$f"
    done
    if [[ -f "$ROOT/usr/share/gregos/skel/starship.toml" ]]; then
        install -m 0644 "$ROOT/usr/share/gregos/skel/starship.toml" \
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

# --- ensure GNOME shell/GDM are absent --------------------------------------
for leftover in \
    "$ROOT/usr/bin/gnome-shell" "$ROOT/usr/bin/gdm" \
    "$ROOT/usr/lib/systemd/system/gdm.service"; do
    [[ -e "$leftover" ]] && die "GNOME shell/GDM leftover: ${leftover#$ROOT}"
done

echo "gregos-setup: configured ${VARIANT} image root at ${ROOT}"
