# gregOS NVIDIA: pinned upstream signed NVIDIA gaming boot layer, which
# already contains the kernel, all signed modules, signed NVIDIA modules,
# initramfs, signed EFI binaries and the Dakota certificate.
kind: stack

depends:
  - gregos/pinned-boot-nvidia.bst
