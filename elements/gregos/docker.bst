# Docker Engine, CLI and plugins (compose, buildx) for the server variants.
#
# The binaries come from Docker's official static release bundle and plugin
# release assets, all statically linked so they run on Dakota's base without
# an RPM stack. Podman and distrobox remain installed; Docker uses its own
# daemon, socket and data root.
#
# Pins must move together (Docker Engine, compose, buildx) and are listed in
# scripts/update_sources.py PINNED until an updater is added.
#
# Unit files mirror moby/moby contrib/init/systemd (docker.service,
# docker.socket) and containerd's systemd unit, with /usr/bin paths.
kind: manual

description: Docker Engine with compose and buildx plugins (server variants)

sources:
- kind: tar
  (?):
  - arch == "x86_64":
      url: docker_download:x86_64/docker-29.10.2.tgz
      ref: 6813af07af22b513006ef8c5a06ce9de8e19342274fdd300999ebd11ef5501d9
  - arch == "aarch64":
      url: docker_download:aarch64/docker-29.10.2.tgz
      ref: 99b00c61e432feedd1c723fb95c9d8b639e7d46948d527346764f467611d205f
  base-dir: docker
- kind: remote
  filename: docker-compose
  (?):
  - arch == "x86_64":
      url: github_files:docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64
      ref: cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359
  - arch == "aarch64":
      url: github_files:docker/compose/releases/download/v5.8.1/docker-compose-linux-aarch64
      ref: e169103deb35aa6633a78eca0a2a0658275d573dd689a33c839c71badfa00cce
- kind: remote
  filename: docker-buildx
  (?):
  - arch == "x86_64":
      url: github_files:docker/buildx/releases/download/v0.39.1/buildx-v0.39.1.linux-amd64
      ref: 903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4
  - arch == "aarch64":
      url: github_files:docker/buildx/releases/download/v0.39.1/buildx-v0.39.1.linux-arm64
      ref: 05c88e0f9152825e609a1cdb391faf14d5f94d23d071eaecb87bae69d98da8b8
- kind: local
  path: files/docker/docker.service
- kind: local
  path: files/docker/docker.socket
- kind: local
  path: files/docker/containerd.service
- kind: local
  path: files/docker/sysusers.conf

build-depends:
- core/sandbox-tools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  install-commands:
  - |
    for binary in docker dockerd containerd containerd-shim-runc-v2 ctr runc docker-init docker-proxy; do
      install -Dm755 "$binary" "%{install-root}%{bindir}/$binary"
    done
  - install -Dm755 docker-compose "%{install-root}%{libexecdir}/docker/cli-plugins/docker-compose"
  - install -Dm755 docker-buildx "%{install-root}%{libexecdir}/docker/cli-plugins/docker-buildx"
  - install -Dm644 docker.service docker.socket containerd.service -t "%{install-root}%{indep-libdir}/systemd/system"
  - install -Dm644 sysusers.conf "%{install-root}%{indep-libdir}/sysusers.d/docker.conf"
  - "%{install-extra}"
