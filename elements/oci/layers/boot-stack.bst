# Harpy: boot layer content comes byte-for-byte from the pinned upstream
# signed image (kernel, signed modules, initramfs, signed systemd-boot/fwupd,
# Dakota certificate and lockdown karg). oci/layers/boot.bst still runs
# include/boot-layer.yml (depmod + certificate/signature verification).
kind: stack

depends:
  - harpy/pinned-boot.bst
