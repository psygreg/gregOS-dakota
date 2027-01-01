# Desktop standard stack: the shared host stack plus desktop-only packages
# and the desktop os-release identity.
kind: stack

depends:
  - oci/layers/bluefin-stack.bst
  - bluefin/deps-desktop.bst
  - oci/os-release.bst
