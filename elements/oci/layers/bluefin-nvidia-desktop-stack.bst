# Desktop NVIDIA stack: shared NVIDIA drivers/host stack, desktop-only
# packages, and both desktop os-release identities.
kind: stack

depends:
  - oci/layers/bluefin-nvidia-stack.bst
  - bluefin/deps-desktop.bst
  - oci/os-release.bst
  - bluefin-nvidia/os-release.bst
