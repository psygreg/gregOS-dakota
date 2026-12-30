kind: manual
description: |
  Root oneshot that mirrors top-level /home entries as /var/home/<name>
  symlinks on installs whose /home is an independent filesystem, so legacy
  /var/home paths from Fedora Atomic systems keep resolving after a bootc
  switch. Leaves the bootc-managed /var/home directory intact and no-ops on
  Dakota's /var/home bind-mount layout (or when /var/home already has data).

sources:
- kind: local
  path: files/var-home-compat-links

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    install -Dm755 bluefin-var-home-compat-links \
            "%{install-root}/usr/libexec/bluefin-var-home-compat-links"
  - |
    install -Dm644 bluefin-var-home-compat-links.service \
            "%{install-root}%{indep-libdir}/systemd/system/bluefin-var-home-compat-links.service"
  - |
    install -Dm644 /dev/null "%{install-root}%{indep-libdir}/systemd/system-preset/80-bluefin-var-home-compat-links.preset"
    cat > "%{install-root}%{indep-libdir}/systemd/system-preset/80-bluefin-var-home-compat-links.preset" <<'PRESET'
    enable bluefin-var-home-compat-links.service
    PRESET
