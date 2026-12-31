# OpenGamingCollective Steam gamescope session, shown to users as Gaming Mode.
#
# Ships the Steam session definition and helper shims used by SteamOS-style
# Gaming Mode. Native gamescope comes from the host gaming stack; Steam itself
# is not shipped by the image and is expected to be installed through Home
# Manager (pkgs.steam) on PATH when Gaming Mode is used.
kind: manual

sources:
- kind: git_repo
  url: github:OpenGamingCollective/gamescope-session-steam.git
  track: main
  ref: 1019f9a2a98b7aaa180c3739901244854b126787

build-depends:
- freedesktop-sdk.bst:bootstrap/bash.bst
- freedesktop-sdk.bst:bootstrap/coreutils.bst
- freedesktop-sdk.bst:components/sed.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:bootstrap/bash.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/polkit.bst
- freedesktop-sdk.bst:components/tar.bst
- gaming/gamescope-session.bst

variables:
  strip-binaries: ''

config:
  install-commands:
  - mkdir -p "%{install-root}/usr"
  - cp -a usr/. "%{install-root}/usr/"
  - |
    desktop="%{install-root}/usr/share/wayland-sessions/gamescope-session-steam.desktop"
    if ! grep -q '^TryExec=' "$desktop"; then
      sed -i '/^Exec=/a TryExec=/usr/bin/gamescope' "$desktop"
    fi
    # Upstream labels the session "Steam Big Picture". Dakota calls it Gaming
    # Mode everywhere a user sees it: the login screen, the desktop launcher,
    # and ujust. Fail the build if upstream drops the lines being renamed.
    sed -i -e 's/^Name=.*/Name=Gaming Mode/' \
           -e 's/^Comment=.*/Comment=Steam Gaming Mode session/' \
           -e '/^Hidden=/d' -e '/^NoDisplay=/d' "$desktop"
    printf '%s\n' 'Hidden=true' >> "$desktop"
    grep -qx 'Name=Gaming Mode' "$desktop"
    grep -qx 'Comment=Steam Gaming Mode session' "$desktop"
    # Steam is not shipped (users install it through Home Manager, Flatpak or
    # Snap), and the Noctalia greeter does not check TryExec. Keep the shipped
    # template hidden; gregos-steam-presence-sync writes a visible copy to
    # /usr/local/share/wayland-sessions only while a Steam install exists, and
    # the session Exec points at the gaming-mode wrapper that resolves it.
    grep -qx 'Hidden=true' "$desktop"
