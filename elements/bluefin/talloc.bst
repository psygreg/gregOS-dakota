kind: manual
description: |
  Hierarchical memory pool allocator (libtalloc) required by cifs-utils
  (mount.cifs, cifs.upcall, cifscreds).

sources:
- kind: anitya
  project-id: 1733
  url: samba_pub:talloc/talloc-{version}.tar.gz
  ref:
    version: 2.6.0
    sha256sum: 26e4cfaaf37ef924b453079fcc08ef5deb612caf6579b11fe29ebedd6f60d93d

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/pkg-config.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst

variables:
  strip-binaries: ""

config:
  configure-commands:
  - |
    PYTHON=python3 ./configure \
      --prefix=%{prefix} \
      --libdir=%{libdir} \
      --mandir=%{mandir} \
      --disable-python
  build-commands:
  - PYTHONHASHSEED=1 python3 buildtools/bin/waf build -j%{max-jobs}
  install-commands:
  - PYTHONHASHSEED=1 python3 buildtools/bin/waf install --destdir="%{install-root}"
  - install -Dm644 LICENSE "%{install-root}%{datadir}/licenses/talloc/LICENSE"
