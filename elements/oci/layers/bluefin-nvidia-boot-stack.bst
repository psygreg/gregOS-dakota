# Harpy NVIDIA: pinned upstream signed NVIDIA gaming boot layer, which
# already contains the kernel, all signed modules, signed NVIDIA modules,
# initramfs, signed EFI binaries and the Dakota certificate.
kind: stack

depends:
  - harpy/pinned-boot-nvidia.bst
