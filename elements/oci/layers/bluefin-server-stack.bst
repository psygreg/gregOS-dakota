# Server standard stack: the shared host stack plus server-only packages
# (Docker, server config, iptables) and the server os-release identity.
kind: stack

depends:
  - oci/layers/bluefin-stack.bst
  - harpy/server-deps.bst
  - oci/os-release-server.bst
