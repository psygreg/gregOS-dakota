# Server-only additions on top of the shared bluefin/deps.bst stack.
kind: stack

depends:
  # Docker Engine + compose/buildx plugins for the server variants.
  # Podman and distrobox stay installed for rootless/container workflows.
  - harpy/docker.bst
  # Tailscale-only SSH zone, enabled sshd, and lingering for user services.
  - harpy/server-config.bst
  # Docker's bridge network rules use iptables; nftables comes from
  # gnomeos-deps/deps.bst.
  - freedesktop-sdk.bst:components/iptables.bst
