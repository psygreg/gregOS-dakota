# gregOS: userspace binaries/libraries assembled by
# scripts/build-userspace-payload.sh (umbriel, Noctalia, greetd, Noctalia
# Greeter, xdg-desktop-portal-umbriel, snapd, Nix, LinuxToys, umbriel-resume,
# Umbriel-Settings, fonts and helpers). The workflow populates
# files/gregos-payload/root before BuildStream runs; the committed placeholder
# keeps the local source path valid for graph validation.
kind: manual

sources:
- kind: local
  path: files/gregos-payload

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    if [ -d root ]; then
      cp -a root/. "%{install-root}/"
    fi
  - "%{install-extra}"

public:
  bst:
    overlap-whitelist:
    - /etc/**
    - /usr/**
