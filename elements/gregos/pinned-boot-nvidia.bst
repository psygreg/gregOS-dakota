# gregOS: NVIDIA variant of the pinned upstream signed boot layer (kernel,
# kernel modules, signed NVIDIA modules, initramfs and signed EFI files) from
# the matching dakota-nvidia-gaming image digest.
kind: manual

sources:
- kind: local
  path: files/upstream-boot/nvidia/root

build-depends:
- core/sandbox-tools.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - cp -a . "%{install-root}/"
  - rm -f "%{install-root}/.keep"
  - |
    link="%{install-root}/usr/lib/systemd/system/multi-user.target.wants/dakota-secure-boot-update.service"
    if [ -f "$link" ] && [ ! -L "$link" ]; then
      ln -sfn ../dakota-secure-boot-update.service "$link"
    fi
  - "%{install-extra}"
