# gregOS runtime overlay: system_files (lid policy, kargs, systemd units,
# Nix/snap helpers, dotfiles, PAM templates, Flatpak declarations and the
# image setup script). Installed after the upstream base; overlaps are
# deliberate where the overlay replaces upstream defaults.
kind: manual

sources:
- kind: local
  path: files/gregos-overlay/root

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - cp -a . "%{install-root}/"
  - "%{install-extra}"

public:
  bst:
    overlap-whitelist:
    - /etc/**
    - /usr/**
