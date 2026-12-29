# gregOS: minimal replacement for GNOME's shell meta stack. Nautilus and
# gnome-disk-utility come from core/meta-gnome-core-apps.bst; this keeps the
# desktop libraries they need without gdm, gnome-shell, mutter or
# gnome-session.
kind: stack

depends:
- gnome-build-meta.bst:core/gnome-desktop.bst
- gnome-build-meta.bst:core/gvfs-daemon.bst
- gnome-build-meta.bst:sdk/adwaita-icon-theme.bst
- gnome-build-meta.bst:sdk/glib-networking.bst
- gnome-build-meta.bst:sdk/gsettings-desktop-schemas.bst
