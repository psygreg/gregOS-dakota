# X cursor to PNG converter; nwg-look's cursor preview uses it.
kind: autotools

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/pkg-config.bst
- freedesktop-sdk.bst:components/libpng.bst
- freedesktop-sdk.bst:components/xorg-lib-xcursor.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/libpng.bst
- freedesktop-sdk.bst:components/xorg-lib-xcursor.bst

config:
  install-commands:
  - '%{make-install}'
  - install -Dm644 COPYING "%{install-root}%{datadir}/licenses/xcur2png/COPYING"
  - "%{install-extra}"

sources:
- kind: git_repo
  url: github:eworm-de/xcur2png.git
  track: '0.*'
  ref: 0.7.1-0-gf582d648f37a9ed2de0c8650947487af8a54d3ad
- kind: patch
  path: patches/xcur2png/0001-fix-implicit-int.patch
