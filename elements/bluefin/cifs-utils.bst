kind: autotools
description: |
  SMB/CIFS client utilities, including mount.cifs/mount.smb3, cifs.upcall and
  cifscreds. util-linux mount delegates CIFS mounts to mount.cifs, which reads
  fstab options such as credentials= and resolves server hostnames in
  userspace; without it kernel mounts fail before authentication.

sources:
- kind: anitya
  project-id: 287
  url: samba_pub:linux-cifs/cifs-utils/cifs-utils-{version}.tar.bz2
  ref:
    version: 7.9
    sha256sum: 9f3750f402520b15c2c8eb52fd485df6ea77e5e66fe5e39ce8ac4386c32c0296

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/pkg-config.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/krb5.bst
- freedesktop-sdk.bst:components/keyutils.bst
- freedesktop-sdk.bst:components/libcap-ng.bst
- bluefin/talloc.bst

environment:
  ROOTSBINDIR: "%{bindir}"

variables:
  # Merged-usr layout (/usr/sbin -> bin): install mount.cifs into /usr/bin so
  # it does not replace the /usr/sbin symlink at compose time.
  conf-local: >-
    --sbindir=%{bindir}
    --libdir=%{libdir}
    --disable-man
    --disable-pam
    --disable-cifsidmap
    --disable-cifsacl
    --disable-smbinfo
    --disable-pythontools

config:
  install-commands:
    (>):
    - install -Dm644 contrib/request-key.d/cifs.spnego.conf "%{install-root}%{sysconfdir}/request-key.d/cifs.spnego.conf"
    - install -Dm644 COPYING "%{install-root}%{datadir}/licenses/cifs-utils/COPYING"
