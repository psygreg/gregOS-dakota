# Server NVIDIA os-release: shadows the base server identity files in the
# nvidia layer. The dep on the base element makes it stage first, so these
# files win the whitelisted overlap.
kind: manual

(@):
  - include/os-release-server.yml

depends:
  (>):
  - oci/os-release-server.bst

variables:
  os-release-repo: harpy-server-nvidia

public:
  bst:
    overlap-whitelist:
      - /usr/lib/os-release
      - /etc/os-release
      - /usr/share/ublue-os/image-info.json
