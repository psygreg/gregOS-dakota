# GTK settings editor that applies themes through gsettings and exports
# gtk-3.0/gtk-4.0 settings.ini, so GTK3/4 apps pick up changes on Wayland.
kind: manual

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:public-stacks/buildsystem-go.bst
- freedesktop-sdk.bst:components/pkg-config.bst
- gnome-build-meta.bst:sdk/gtk+-3.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- gnome-build-meta.bst:sdk/gtk+-3.bst
- gnome-build-meta.bst:core-deps/libcanberra.bst
- bluefin/xcur2png.bst

variables:
  strip-binaries: ""

environment:
  GOROOT: "%{libdir}/go"
  GOARCH: "%{go-arch}"
  GOCACHE: "%{build-root}/_gocache"
  GOTOOLCHAIN: local
  CGO_ENABLED: "1"

config:
  build-commands:
  # go_module appends require-block modules as explicit but misses the
  # single-line `require golang.org/x/sys` in go.mod; use the go mod vendor
  # modules.txt instead (as distrobox does).
  - mv -vf modules.txt vendor/modules.txt
  - |
    go build -mod=vendor -trimpath -buildvcs=false \
      -ldflags="-s -w" -o bin/nwg-look .

  install-commands:
  - install -Dm755 bin/nwg-look "%{install-root}%{bindir}/nwg-look"
  - install -Dm644 stuff/main.glade "%{install-root}%{datadir}/nwg-look/main.glade"
  - |
    install -d "%{install-root}%{datadir}/nwg-look/langs"
    install -m644 langs/*.json "%{install-root}%{datadir}/nwg-look/langs/"
  - install -Dm644 stuff/nwg-look.desktop "%{install-root}%{datadir}/applications/nwg-look.desktop"
  - install -Dm644 stuff/nwg-look.svg "%{install-root}%{datadir}/icons/hicolor/scalable/apps/nwg-look.svg"
  - install -Dm644 stuff/nwg-look.svg "%{install-root}%{datadir}/pixmaps/nwg-look.svg"
  - install -Dm644 README.md "%{install-root}%{datadir}/doc/nwg-look/README.md"
  - install -Dm644 LICENSE "%{install-root}%{datadir}/licenses/nwg-look/LICENSE"
  - "%{install-extra}"

sources:
- kind: git_repo
  url: github:nwg-piotr/nwg-look.git
  track: 'v*.*.*'
  ref: v1.2.1-0-gb9cc3e6b85fcb0aa04c1e66f092ebbca7e245b7f

- kind: local
  path: files/nwg-look/modules.txt

- kind: go_module
  url: github:gotk3/gotk3.git
  module: github.com/gotk3/gotk3
  ref:
    go-version: v0.6.5-0.20240618185848-ff349ae13f56
    git-ref: ff349ae13f56717adc27a4309d949777d195a170

- kind: go_module
  url: github:sirupsen/logrus.git
  module: github.com/sirupsen/logrus
  ref:
    go-version: v1.10.2
    git-ref: v1.10.2-0-g6d6a132bc03324d4ceb78e1b927f995d014cda20

- kind: go_module
  url: github:golang/sys.git
  module: golang.org/x/sys
  ref:
    go-version: v0.49.0
    git-ref: v0.49.0-0-gb6b8557e8e2974925aec7a136ba0e323eedc5f43
