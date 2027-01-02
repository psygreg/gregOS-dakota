#!/bin/bash
# Runs inside the latest-stable Fedora payload builder container. Produces a root tree in
# /out containing the Harpy userspace additions (binaries, data and a private
# library tree at /usr/lib/harpy/fedora/lib). Kept intentionally independent
# of Dakota's base libs/ABI by copying the Fedora closure (same glibc ABI as
# the matching Dakota/FDSDK base).
set -euo pipefail

OUT=/out
LTCACHE=/var/tmp/lt-cache
ASSET_CACHE="${HARPY_ASSET_CACHE:-/var/tmp/harpy-assets}"
ACTIVE_ASSET_LIST="$ASSET_CACHE/.active-downloads"
mkdir -p "$OUT" "$LTCACHE" "$ASSET_CACHE/downloads" "$ASSET_CACHE/src"
: > "$ACTIVE_ASSET_LIST"
rm -rf "$OUT"/* "$OUT"/.[!.]* 2>/dev/null || true

export LC_ALL=C

# Derive the release from the actual container so the container image, COPR
# repository and Terra repository move to the next Fedora stable together.
FEDORA_RELEASE=""
if [[ -r /etc/os-release ]]; then
    FEDORA_RELEASE="$(. /etc/os-release && printf '%s' "${VERSION_ID:-}")"
fi
if [[ ! "$FEDORA_RELEASE" =~ ^[0-9]+$ ]]; then
    echo "FATAL: could not determine Fedora release from /etc/os-release" >&2
    exit 1
fi

gh_curl() {
    if [[ -n "${GITHUB_TOKEN:-}" ]]; then
        curl -fsSL -H "Authorization: Bearer ${GITHUB_TOKEN}" "$@"
    else
        curl -fsSL "$@"
    fi
}
gh_latest() {
    gh_curl "https://api.github.com/repos/$1/releases/latest"
}
gh_main_sha() {
    gh_curl "https://api.github.com/repos/$1/commits/main" | jq -r '.sha // empty'
}
cached_url_path() {
    local url="$1" key cache_file tmp
    key="$(printf '%s' "$url" | sha256sum | cut -d' ' -f1)"
    cache_file="$ASSET_CACHE/downloads/$key"
    if [[ ! -s "$cache_file" ]]; then
        echo "== downloading $url" >&2
        tmp="$cache_file.tmp.$$"
        curl -fsSL "$url" -o "$tmp"
        mv "$tmp" "$cache_file"
    else
        echo "== cached: $url" >&2
    fi
    printf 'downloads/%s\n' "$key" >> "$ACTIVE_ASSET_LIST"
    printf '%s' "$cache_file"
}
fetch_cached_url() {
    local url="$1" dest="$2" file
    file="$(cached_url_path "$url")"
    install -D -m 0644 "$file" "$dest"
}

echo "== installing Fedora ${FEDORA_RELEASE} packages =="
dnf5 install -y --refresh --setopt=install_weak_deps=False \
    greetd noctalia xorg-x11-server-Xwayland snapd squashfuse busybox \
    nix nix-daemon nix-legacy patchelf binutils jq curl tar zstd xz \
    cpio rpm2cpio adw-gtk3-theme blackbox-terminal \
    kde-connect kde-connect-nautilus fuse-sshfs

# noctalia-greeter and Umbriel are in Terra; use a transient repo (do not
# modify image repos). Umbriel's XDG desktop portal backend ships alongside it
# for screenshots, screen sharing, input capture and global shortcuts.
dnf5 install -y --refresh --setopt=install_weak_deps=False \
    --repofrompath="terra,https://repos.fyralabs.com/terra${FEDORA_RELEASE}" \
    --setopt='terra.gpgcheck=0' \
    --setopt='terra.repo_gpgcheck=0' \
    --setopt='terra.skip_if_unavailable=false' \
    --enable-repo=terra \
    noctalia-greeter umbriel xdg-desktop-portal-umbriel

PKGS=(
    greetd noctalia noctalia-greeter umbriel xdg-desktop-portal-umbriel \
    xorg-x11-server-Xwayland
    snapd squashfuse busybox nix nix-core nix-daemon nix-legacy nix-system
    adw-gtk3-theme blackbox-terminal
    # KDE Connect (desktop variants; setup-image.sh trims these from servers).
    # The daemon and CLI are driven by the bundled Noctalia Phone Connect
    # plugin; the GUI/QML packages keep the standalone KDE Connect apps usable.
    kde-connect kde-connect-libs kdeconnectd kde-connect-nautilus fuse-sshfs \
    qt6-qtbase qt6-qtbase-gui qt6-qtsvg qt6-qtdeclarative \
    qt6-qt5compat qt6-qtmultimedia qt6-qtquicktimeline \
    kf6-qqc2-desktop-style kf6-kirigami kf6-kirigami-addons \
    kf6-knotifications kf6-kconfig kf6-kcmutils kf6-kcoreaddons \
    kf6-kguiaddons kf6-ki18n kf6-kiconthemes kf6-kwindowsystem \
    kf6-kpeople kf6-sonnet kf6-kcontacts \
    qca-qt6 qca-qt6-ossl
)
# Include packages owning the binaries we rely on (Umbriel libs, nix libs, etc.).
for p in /usr/bin/umbriel /usr/bin/start-umbriel /usr/bin/noctalia \
         /usr/bin/noctalia-greeter /usr/bin/noctalia-greeter-compositor \
         /usr/bin/noctalia-greeter-session \
         /usr/bin/Xwayland \
         /usr/bin/greetd /usr/bin/snap /usr/libexec/snapd/snapd \
         /usr/libexec/snapd/snap-confine /usr/bin/nix /usr/bin/nix-daemon \
         /usr/bin/nix-store /usr/bin/blackbox-terminal \
         /usr/bin/kdeconnect-cli /usr/bin/kdeconnectd /usr/bin/sshfs \
         /usr/share/nautilus-python/extensions/kdeconnect-share.py \
         /usr/libexec/xdg-desktop-portal-umbriel; do
    if [[ -e "$p" ]]; then
        pkg="$(rpm -qf --qf '%{NAME}\n' "$p" 2>/dev/null | head -n1 || true)"
        [[ -n "$pkg" ]] && PKGS+=("$pkg")
    fi
done
# Unique list
mapfile -t PKGS < <(printf '%s\n' "${PKGS[@]}" | sort -u)

copy_one() {
    local src="$1" dest="$2"
    [[ -e "$src" || -L "$src" ]] || return 0
    install -d "$(dirname "$dest")"
    cp -a --remove-destination "$src" "$dest"
}

echo "== copying package files =="
for pkg in "${PKGS[@]}"; do
    rpm -ql "$pkg" 2>/dev/null | while IFS= read -r path; do
        [[ -e "$path" || -L "$path" ]] || continue
        case "$path" in
            /etc/*|/var/*|/nix/*|/usr/lib/.build-id/*|/usr/share/doc/*|/usr/share/licenses/*|/usr/share/man/*|/usr/share/locale/*|/usr/share/info/*)
                continue ;;
            # Keep the base image's GStreamer stack for local audio instead of
            # shipping Fedora's large FFmpeg media backend from qt6-qtmultimedia.
            /usr/lib64/qt6/plugins/multimedia/libffmpegmediaplugin.so)
                continue ;;
        esac
        dest="$OUT$path"
        case "$path" in
            /usr/sbin/*) dest="$OUT/usr/bin/${path#/usr/sbin/}" ;;
            /sbin/*)     dest="$OUT/usr/bin/${path#/sbin/}" ;;
            /bin/*)      dest="$OUT/usr/bin/${path#/bin/}" ;;
        esac
        if [[ -d "$path" && ! -L "$path" ]]; then
            install -d "$dest"
            continue
        fi
        copy_one "$path" "$dest"
    done
done

# Runtime tools for the Nix graphics generator (not part of the image PATH
# contract, so keep them private with their library closure).
install -d "$OUT/usr/lib/harpy/tools"
for tool in patchelf readelf; do
    if [[ -x "/usr/bin/$tool" ]]; then
        install -Dm755 "/usr/bin/$tool" "$OUT/usr/lib/harpy/tools/$tool"
    fi
done

# KDE Connect's session autostart lives under /etc/xdg/autostart, which the
# package copy skips so the payload never overwrites image-owned /etc config.
# Keep just this desktop entry so kdeconnectd also starts with a normal login.
install -d "$OUT/etc/xdg/autostart"
install -m 0644 /etc/xdg/autostart/org.kde.kdeconnect.daemon.desktop \
    "$OUT/etc/xdg/autostart/org.kde.kdeconnect.daemon.desktop"

# Nix configuration files (kept separate from Fedora's package-owned /etc paths
# that must not overwrite Dakota's).
install -d "$OUT/etc/profile.d"
if [[ -f /etc/nix/nix.conf ]]; then
    install -Dm644 /etc/nix/nix.conf "$OUT/etc/nix/nix.conf"
fi
for f in /etc/nix/registry.json; do
    [[ -f "$f" ]] && install -Dm644 "$f" "$OUT$f"
done
[[ -f /etc/profile.d/nix-daemon.sh ]] \
    && install -Dm644 /etc/profile.d/nix-daemon.sh "$OUT/etc/profile.d/nix-daemon.sh"

# LinuxToys RPM from latest GitHub release
echo "== fetching LinuxToys / helpers =="
lt_url="$(gh_latest psygreg/linuxtoys | jq -r '.assets[] | select(.name | test("linuxtoys-.*\\.x86_64\\.rpm$")) | .browser_download_url' | head -n1)"
[[ -n "$lt_url" ]] || { echo "FATAL: LinuxToys RPM URL missing" >&2; exit 1; }
fetch_cached_url "$lt_url" "$LTCACHE/linuxtoys.rpm"
rm -rf "$LTCACHE/lt-root" && mkdir -p "$LTCACHE/lt-root"
(cd "$LTCACHE/lt-root" && rpm2cpio "$LTCACHE/linuxtoys.rpm" | cpio -idmu --quiet)
cp -a "$LTCACHE/lt-root/usr/." "$OUT/usr/"

# umbriel-resume
ur_url="$(gh_latest psygreg/umbriel-resume | jq -r '.assets[] | select(.name == "umbriel-resume") | .browser_download_url' | head -n1)"
[[ -n "$ur_url" ]] || { echo "FATAL: umbriel-resume asset missing" >&2; exit 1; }
fetch_cached_url "$ur_url" "$OUT/usr/bin/umbriel-resume"
chmod 0755 "$OUT/usr/bin/umbriel-resume"

# latencydevil
ld_url="$(gh_latest psygreg/latencydevil | jq -r '.assets[] | select(.name == "latencydevil") | .browser_download_url' | head -n1)"
[[ -n "$ld_url" ]] || { echo "FATAL: latencydevil asset missing" >&2; exit 1; }
fetch_cached_url "$ld_url" "$OUT/usr/bin/latencydevil"
chmod 0755 "$OUT/usr/bin/latencydevil"

# starship (musl static)
st_url="$(gh_latest starship/starship | jq -r '.assets[] | select(.name == "starship-x86_64-unknown-linux-musl.tar.gz") | .browser_download_url' | head -n1)"
[[ -n "$st_url" ]] || { echo "FATAL: starship asset missing" >&2; exit 1; }
mkdir -p "$LTCACHE/starship"
st_tar="$(cached_url_path "$st_url")"
tar -xz -C "$LTCACHE/starship" -f "$st_tar"
install -Dm755 "$LTCACHE/starship/starship" "$OUT/usr/bin/starship"

# JetBrainsMono Nerd Font
font_url="$(gh_latest ryanoasis/nerd-fonts | jq -r '.assets[] | select(.name == "JetBrainsMono.tar.xz") | .browser_download_url' | head -n1)"
[[ -n "$font_url" ]] || { echo "FATAL: JetBrainsMono Nerd Font asset missing" >&2; exit 1; }
rm -rf "$LTCACHE/font" && mkdir -p "$LTCACHE/font"
font_tar="$(cached_url_path "$font_url")"
tar -xJ -C "$LTCACHE/font" -f "$font_tar"
install -d "$OUT/usr/share/fonts/JetBrainsMonoNerdFont"
find "$LTCACHE/font" -maxdepth 1 -type f -name '*.ttf' -exec cp -a {} "$OUT/usr/share/fonts/JetBrainsMonoNerdFont/" \;

# sloth-bash defaults (pin the branch to its current commit so cached files
# are reused until upstream actually moves).
sloth_sha="$(gh_main_sha psygreg/sloth-bash || true)"
sloth_ref="${sloth_sha:-main}"
install -d "$OUT/usr/share/harpy/skel"
for f in sloth-bash alias-list; do
    fetch_cached_url "https://raw.githubusercontent.com/psygreg/sloth-bash/${sloth_ref}/$f" \
        "$OUT/usr/share/harpy/skel/$f"
done
fetch_cached_url "https://raw.githubusercontent.com/psygreg/sloth-bash/${sloth_ref}/starship.toml" \
    "$OUT/usr/share/harpy/skel/starship.toml"

# Umbriel-Settings (AppImage extracted at build time; it bundles Python and Qt
# so it does not depend on Dakota's Python or Qt ABI)
echo "== fetching Umbriel-Settings =="
us_url="$(gh_latest 0rz0rz0rz/Umbriel-Settings | jq -r '.assets[] | select(.name | test("^Umbriel-Settings-.*-x86_64\\.AppImage$")) | .browser_download_url' | head -n1)"
[[ -n "$us_url" ]] || { echo "FATAL: Umbriel-Settings AppImage missing" >&2; exit 1; }
us_appimage="$(cached_url_path "$us_url")"
rm -rf "$LTCACHE/umbriel-settings" && mkdir -p "$LTCACHE/umbriel-settings"
install -m 0755 "$us_appimage" "$LTCACHE/umbriel-settings/Umbriel-Settings.AppImage"
(cd "$LTCACHE/umbriel-settings" && ./Umbriel-Settings.AppImage --appimage-extract >/dev/null)
[[ -d "$LTCACHE/umbriel-settings/squashfs-root" ]] \
    || { echo "FATAL: Umbriel-Settings AppImage extraction failed" >&2; exit 1; }
install -d "$OUT/usr/lib/harpy/umbriel-settings"
cp -a "$LTCACHE/umbriel-settings/squashfs-root/." "$OUT/usr/lib/harpy/umbriel-settings/"
cat > "$OUT/usr/bin/umbriel-settings" <<'EOF'
#!/bin/sh
exec /usr/lib/harpy/umbriel-settings/AppRun "$@"
EOF
chmod 0755 "$OUT/usr/bin/umbriel-settings"
# Expose the extracted app in the desktop menu; the AppImage root carries the
# desktop entry and icon appimagetool generated, but nothing installs them.
install -d "$OUT/usr/share/applications" \
    "$OUT/usr/share/icons/hicolor/128x128/apps"
us_desktop="$LTCACHE/umbriel-settings/squashfs-root/umbriel-settings.desktop"
if [[ -f "$us_desktop" ]]; then
    sed -e 's|^Exec=.*|Exec=umbriel-settings %f|' \
        -e 's|^Icon=.*|Icon=umbriel-settings|' \
        "$us_desktop" > "$OUT/usr/share/applications/umbriel-settings.desktop"
else
    cat > "$OUT/usr/share/applications/umbriel-settings.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Umbriel Settings
Comment=Configure the Umbriel desktop environment
Exec=umbriel-settings %f
Icon=umbriel-settings
Terminal=false
Categories=Settings;DesktopSettings;
StartupNotify=true
StartupWMClass=umbriel-settings
EOF
fi
chmod 0644 "$OUT/usr/share/applications/umbriel-settings.desktop"
# The AppImage root's umbriel-settings.png is a symlink into hicolor; follow
# the real PNG instead of stopping at maxdepth 3, which missed it.
us_icon="$(find "$LTCACHE/umbriel-settings/squashfs-root" -type f \
    -name 'umbriel-settings.png' -print -quit)"
if [[ -n "$us_icon" ]]; then
    us_size="$(basename "$(dirname "$(dirname "$us_icon")")")"
    [[ "$us_size" =~ ^[0-9]+x[0-9]+$ ]] || us_size=256x256
    install -d "$OUT/usr/share/icons/hicolor/$us_size/apps"
    install -m 0644 "$us_icon" \
        "$OUT/usr/share/icons/hicolor/$us_size/apps/umbriel-settings.png"
else
    echo "WARNING: Umbriel-Settings icon not found in AppImage" >&2
fi

# Prune superseded downloaded assets only after every fetch in this run has
# succeeded. The active list is written by cached_url_path above.
declare -A active_downloads=()
while IFS= read -r rel; do
    [[ -n "$rel" ]] && active_downloads["$rel"]=1
done < <(sort -u "$ACTIVE_ASSET_LIST")
find "$ASSET_CACHE/downloads" -mindepth 1 -maxdepth 1 -type f -print0 |
while IFS= read -r -d '' path; do
    name="${path##*/}"
    if [[ -z "${active_downloads[downloads/$name]:-}" ]]; then
        rm -f -- "$path"
    fi
done
rm -f "$ACTIVE_ASSET_LIST"

echo "== bundling ELF dependencies =="
LIBDIR="$OUT/usr/lib/harpy/fedora/lib"
install -d "$LIBDIR"

# Move any package-installed /usr/lib64 libraries into the private lib dir;
# Dakota's /usr/lib64 only carries the loader symlink. Qt's compiled-in plugin
# and QML search paths point at /usr/lib64/qt6, so preserve that subtree in
# place; its ELF files still receive the private RPATH below.
if [[ -d "$OUT/usr/lib64" ]]; then
    qt_keep="$OUT/usr/lib64.qt-keep"
    if [[ -d "$OUT/usr/lib64/qt6" ]]; then
        rm -rf "$qt_keep"
        install -d "$qt_keep"
        mv "$OUT/usr/lib64/qt6" "$qt_keep/qt6"
    fi
    find "$OUT/usr/lib64" -maxdepth 1 -mindepth 1 -exec cp -a {} "$LIBDIR/" \;
    rm -rf "$OUT/usr/lib64"
    if [[ -d "$qt_keep/qt6" ]]; then
        install -d "$OUT/usr/lib64"
        mv "$qt_keep/qt6" "$OUT/usr/lib64/qt6"
    fi
    rm -rf "$qt_keep"
fi

core_re='^(linux-vdso|ld-linux|libc\.so|libm\.so|libpthread\.so|libdl\.so|librt\.so|libutil\.so|libresolv\.so|libanl\.so|libnsl\.so|libmvec\.so|libnss_)'
# Use Dakota's own system/graphics/integration stack where ABI-compatible:
# glibc, graphics loaders/drivers (variant-specific Mesa/NVIDIA), PAM (module
# path), systemd/udev and Wayland/PipeWire protocol libraries.
system_re='^(libEGL|libGL|libGLX|libGLESv1_CM|libGLESv2|libOpenGL|libGLdispatch|libgbm|libdrm|libvulkan|libwayland-client|libwayland-server|libwayland-egl|libwayland-cursor|libpam|libpam_misc|libsystemd|libudev)(\.so|$)'
# Dakota's GNOME 51 / FDSDK SDK currently ships the same desktop stack as
# Fedora 45 (GTK 4.24.2, GTK 3.24.52, libadwaita 1.10.0, VTE 0.84.3,
# gnome-desktop 51.0, gdk-pixbuf 2.44.x, GStreamer, PipeWire, libinput,
# GeoClue, UPower, Colord, GLib/Cairo/Pango, libsecret, libsoup 3,
# JSON-GLib, GLycin, oo7/GCR4, Adwaita icons/cursors). Keep the payload
# Fedora release aligned with the upstream Dakota/FDSDK base so the bundled
# applications remain ABI-compatible; use the base copies instead of
# bundling duplicate libraries.
system_re="$system_re"'|^lib(glib-2\.0|gobject-2\.0|gio-2\.0|gmodule-2\.0|girepository-2\.0|cairo|cairo-gobject|pango-1\.0|pangocairo-1\.0|pangoft2-1\.0|harfbuzz|fontconfig|freetype|gdk_pixbuf-2\.0|atk-1\.0|atk-bridge-2\.0|atspi|gtk-4|gtk-3|gdk-3|adwaita-1|vte-2\.91-gtk4|vte-2\.91|gnome-desktop-3|gnome-desktop-4|gnome-bg-4|glycin|glycin-gtk4|json-glib-1\.0|libsecret-1|libsoup-3\.0|libxml2|libnotify|libinput|libevdev|libseat|libwacom|libxkbcommon|geoclue-2|colord|upower-glib|pipewire-0\.3|spa-0\.2|wireplumber-0\.5|polkit-gobject-1|polkit-agent-1|gcr-4)(\.so|$)'
system_re="$system_re"'|^lib(gst[a-z0-9-]*-1\.0|gstreamer-1\.0)(\.so|$)'
system_re="$system_re"'|^lib(EGL_mesa|GLX_mesa|EGL_nvidia|GLX_nvidia)'

declare -A seen=()
add_lib() {
    local src="$1" base
    [[ -e "$src" || -L "$src" ]] || return 0
    base="$(basename "$src")"
    [[ "$base" =~ $core_re ]] && return 0
    [[ "$base" =~ $system_re ]] && return 0
    [[ -n "${seen[$base]:-}" ]] && return 0
    seen[$base]=1
    cp -L --remove-destination "$src" "$LIBDIR/$base"
    chmod 0644 "$LIBDIR/$base" 2>/dev/null || true
    while IFS= read -r dep; do
        [[ -n "$dep" ]] || continue
        add_lib "$dep"
    done < <(ldd "$src" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i ~ /^\//) {print $i; break}}')
}

# First collect the closure of every ELF in the payload. The extracted
# Umbriel-Settings AppImage is self-contained (bundled Python, Qt, WebEngine),
# so leave its tree untouched by the Fedora library closure patcher.
mapfile -t ELFS < <(find "$OUT/usr" -path "$OUT/usr/lib/harpy/umbriel-settings" -prune -o -type f -exec sh -c '
    for f do
        [ "$(head -c 4 "$f" 2>/dev/null | od -An -tx1 | tr -d " \n")" = "7f454c46" ] && printf "%s\n" "$f"
    done' sh {} +)
for f in "${ELFS[@]}"; do
    [[ -L "$f" ]] && continue
    while IFS= read -r dep; do
        [[ -n "$dep" ]] || continue
        add_lib "$dep"
    done < <(ldd "$f" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i ~ /^\//) {print $i; break}}')
done

# Patch every dynamic ELF in the payload and private lib dir to find the
# private closure first. Static binaries (busybox, snap) are left untouched.
patch_elf() {
    local f="$1"
    if ldd "$f" 2>&1 | grep -q 'not a dynamic executable\|statically linked'; then
        return 0
    fi
    patchelf --set-rpath '/usr/lib/harpy/fedora/lib' "$f" >/dev/null 2>&1 || true
}
for f in "${ELFS[@]}"; do patch_elf "$f"; done
while IFS= read -r -d '' f; do patch_elf "$f"; done < <(find "$LIBDIR" -type f -print0)

# Sanity: required entrypoints must exist.
for req in /usr/bin/umbriel /usr/bin/start-umbriel /usr/libexec/xdg-desktop-portal-umbriel \
           /usr/bin/noctalia /usr/bin/noctalia-greeter \
           /usr/bin/Xwayland /usr/bin/greetd /usr/bin/snap /usr/bin/nix \
           /usr/bin/nix-daemon /usr/bin/linuxtoys /usr/bin/umbriel-resume \
           /usr/bin/latencydevil /usr/bin/starship /usr/bin/umbriel-settings \
           /usr/bin/kdeconnect-cli /usr/bin/kdeconnectd /usr/bin/sshfs \
           /usr/lib64/qt6/plugins/kdeconnect/kdeconnect_sftp.so; do
    [[ -x "$OUT$req" ]] || { echo "FATAL: missing payload file $req" >&2; exit 1; }
done
[[ -f "$OUT/usr/share/nautilus-python/extensions/kdeconnect-share.py" ]] \
    || { echo "FATAL: missing KDE Connect Nautilus extension" >&2; exit 1; }
[[ -s "$LIBDIR/libs.placeholder" ]] 2>/dev/null || true
printf 'payload built: %s ELF roots, %s private libraries\n' \
    "${#ELFS[@]}" "$(find "$LIBDIR" -maxdepth 1 -type f | wc -l)"
