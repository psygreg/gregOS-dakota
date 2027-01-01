# Server-only firewall zones, SSH server defaults and user linger setup.
#
# - tailscale zone: binds tailscale0 (SSH only), accepts all traffic from
#   loopback and private LAN ranges, and allows SSH from the tailnet.
# - lax default zone: same as upstream gnome-build-meta but without ssh, so
#   SSH is reachable only through the tailscale zone.
# - sshd.service is enabled despite FDSDK's openssh.preset disabling it;
#   80-server.preset sorts before openssh.preset, so its enable wins.
# - harpy-enable-linger enables systemd linger for local human users at boot
#   (and when /etc/passwd changes) so user services and rootless containers
#   start without an active login.
kind: manual

description: Server firewall zone, SSH defaults and systemd linger (server variants)

sources:
- kind: local
  path: files/server/lax.xml
- kind: local
  path: files/server/tailscale.xml
- kind: local
  path: files/server/50-harpy-server.conf
- kind: local
  path: files/server/80-server.preset
- kind: local
  path: files/server/enable-linger
- kind: local
  path: files/server/harpy-enable-linger.service
- kind: local
  path: files/server/harpy-enable-linger.path

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
# Stage after upstream firewalld/openssh so our zone and preset override them.
- gnome-build-meta.bst:gnomeos-deps/firewalld.bst
- freedesktop-sdk.bst:components/openssh-systemd.bst

public:
  bst:
    overlap-whitelist:
    - /usr/lib/firewalld/zones/lax.xml
    - /usr/lib/firewalld/zones/tailscale.xml

variables:
  strip-binaries: ""

config:
  install-commands:
  - install -Dm644 lax.xml "%{install-root}%{indep-libdir}/firewalld/zones/lax.xml"
  - install -Dm644 tailscale.xml "%{install-root}%{indep-libdir}/firewalld/zones/tailscale.xml"
  - install -Dm644 50-harpy-server.conf "%{install-root}%{sysconfdir}/ssh/sshd_config.d/50-harpy-server.conf"
  - install -Dm644 80-server.preset "%{install-root}%{indep-libdir}/systemd/system-preset/80-server.preset"
  - install -Dm755 enable-linger "%{install-root}%{prefix}/libexec/harpy/enable-linger"
  - install -Dm644 harpy-enable-linger.service "%{install-root}%{indep-libdir}/systemd/system/harpy-enable-linger.service"
  - install -Dm644 harpy-enable-linger.path "%{install-root}%{indep-libdir}/systemd/system/harpy-enable-linger.path"
  - "%{install-extra}"
