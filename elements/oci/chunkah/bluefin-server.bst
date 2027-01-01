# Chunkah ownership for the exact server compose artifact, without replaying it.
kind: chunkah-ownership

build-depends:
  - oci/layers/bluefin-server.bst
  - oci/layers/bluefin-server-stack.bst
  - oci/layers/brew-toolchain.bst
  - oci/chunkah/brew-toolchain.bst

config:
  layer-dependency: oci/layers/bluefin-server.bst
  provenance-dependencies:
    - oci/layers/bluefin-server-stack.bst
    - oci/layers/brew-toolchain.bst
  metadata-dependencies:
    - oci/chunkah/brew-toolchain.bst
  inherit-from-components:
    - oci/layers/brew-toolchain.bst
