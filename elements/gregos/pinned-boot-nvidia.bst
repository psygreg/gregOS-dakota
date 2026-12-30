# gregOS: NVIDIA variant of the pinned upstream signed boot layer (kernel,
# kernel modules, signed NVIDIA modules, initramfs and signed EFI files) from
# the matching dakota-nvidia-gaming image digest. Only the dakota-secure-boot
# helper is overridden with the fork's version (see sources below).
kind: manual

sources:
- kind: local
  path: files/upstream-boot/nvidia/root
# Fork override: the upstream helper installs a systemd-boot chain that
# cannot read BLS entries on legacy GRUB layouts (separate ext4 /boot from
# Bluefin/Bazzite switches). Replaced with files/secure-boot/dakota-secure-boot.
- kind: local
  path: files/secure-boot
  directory: gregos-secure-boot

build-depends:
- core/sandbox-tools.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - cp -a . "%{install-root}/"
  - rm -rf "%{install-root}/gregos-secure-boot"
  - install -Dm755 gregos-secure-boot/dakota-secure-boot "%{install-root}/usr/libexec/dakota-secure-boot"
  - rm -f "%{install-root}/.keep"
  - |
    link="%{install-root}/usr/lib/systemd/system/multi-user.target.wants/dakota-secure-boot-update.service"
    if [ -f "$link" ] && [ ! -L "$link" ]; then
      ln -sfn ../dakota-secure-boot-update.service "$link"
    fi
  - "%{install-extra}"
