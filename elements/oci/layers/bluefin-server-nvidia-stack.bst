# Server NVIDIA stack: shared NVIDIA drivers/host stack, server-only
# packages, and both server os-release identities.
kind: stack

depends:
  - oci/layers/bluefin-nvidia-stack.bst
  - harpy/server-deps.bst
  - oci/os-release-server.bst
  - bluefin-nvidia/os-release-server.bst
