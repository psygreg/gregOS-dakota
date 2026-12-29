# gregOS: upstream signed boot layer, pinned from the matching published
# upstream image. The private signing key stays with Project Bluefin; these
# files are copied byte-for-byte from the signed image by
# scripts/fetch-upstream-boot.sh before the BuildStream build.
#
# include/boot-layer.yml verifies the kernel and every module against the
# pinned Dakota certificate and runs depmod on the result.
kind: manual

sources:
- kind: local
  path: files/upstream-boot/default/root

build-depends:
- core/sandbox-tools.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - cp -a . "%{install-root}/"
  - rm -f "%{install-root}/.keep"
  # podman cp dereferences the wants symlink; restore it as a unit enable link.
  - |
    link="%{install-root}/usr/lib/systemd/system/multi-user.target.wants/dakota-secure-boot-update.service"
    if [ -f "$link" ] && [ ! -L "$link" ]; then
      ln -sfn ../dakota-secure-boot-update.service "$link"
    fi
  - "%{install-extra}"
