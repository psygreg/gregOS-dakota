# gregOS: upstream signed boot layer, pinned from the matching published
# upstream image. The private signing key stays with Project Bluefin; the
# kernel, modules, initramfs and EFI binaries are copied byte-for-byte from
# the signed image by scripts/fetch-upstream-boot.sh before the BuildStream
# build. The fork replaces only the dakota-secure-boot helper (see below).
#
# include/boot-layer.yml verifies the kernel and every module against the
# pinned Dakota certificate and runs depmod on the result.
kind: manual

sources:
- kind: local
  path: files/upstream-boot/default/root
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
  # podman cp dereferences the wants symlink; restore it as a unit enable link.
  - |
    link="%{install-root}/usr/lib/systemd/system/multi-user.target.wants/dakota-secure-boot-update.service"
    if [ -f "$link" ] && [ ! -L "$link" ]; then
      ln -sfn ../dakota-secure-boot-update.service "$link"
    fi
  - "%{install-extra}"
