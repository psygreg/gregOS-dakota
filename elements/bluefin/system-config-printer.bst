# Standalone Printer Settings application (system-config-printer).
#
# Upstream gnome-build-meta's core-deps/system-config-printer.bst builds the
# package only as a helper library for gnome-control-center and deletes the
# GUI binaries, desktop entry, icons, translations and UI files. gregOS
# removes gnome-control-center/shell, so override that element with the full
# application and its Print Settings launcher.
kind: autotools

sources:
- kind: anitya
  project-id: 8855
  url: github_files:OpenPrinting/system-config-printer/releases/download/v{version}/system-config-printer-{version}.tar.xz
  ref:
    version: 1.5.18
    sha256sum: b1a69e1b4ec2add569a87aeca811a37c5361ee6ae327ec852b79e64223e34bee

build-depends:
- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst
- freedesktop-sdk.bst:components/desktop-file-utils.bst
- freedesktop-sdk.bst:components/docbook-xsl.bst
- freedesktop-sdk.bst:components/libxslt.bst
- freedesktop-sdk.bst:components/xmlto.bst
- freedesktop-sdk.bst:components/cups.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/python3-setuptools.bst

depends:
- freedesktop-sdk.bst:public-stacks/runtime-minimal.bst
- freedesktop-sdk.bst:components/python3.bst
- freedesktop-sdk.bst:components/python3-dbus.bst
- freedesktop-sdk.bst:components/python3-requests.bst
- freedesktop-sdk.bst:components/cups-daemon.bst
- freedesktop-sdk.bst:components/systemd.bst
- gnome-build-meta.bst:sdk/pygobject.bst
- gnome-build-meta.bst:sdk/gtk+-3.bst
- gnome-build-meta.bst:sdk/libnotify.bst
- gnome-build-meta.bst:core-deps/pycups.bst
- gnome-build-meta.bst:core-deps/cups-pk-helper.bst

config:
  install-commands:
    (>):
    # Match Fedora's main system-config-printer package: the legacy print-job
    # notification applet and its XDG autostart entry live in a separate
    # subpackage and are not started on an Umbriel/Noctalia session.
    - rm -f "%{install-root}%{bindir}/system-config-printer-applet"
      "%{install-root}%{sysconfdir}/xdg/autostart/print-applet.desktop"
      "%{install-root}%{mandir}/man1/system-config-printer-applet.1"
      "%{install-root}%{datadir}/system-config-printer/applet.py"
    - rm -rf "%{install-root}%{datadir}/system-config-printer/__pycache__"
