# Desktop-only additions on top of the shared bluefin/deps.bst stack.
# Server images use the same common stack without these elements.
kind: stack

depends:
  # Desktop/documentation-only content and utilities; server images are
  # intended to stay lighter.
  - bluefin/bluefin-docs.bst
  - bluefin/wallpapers.bst
  - bluefin/user-avatars.bst
  - bluefin/gnome-epub-thumbnailer.bst
  - bluefin/evolution-ews.bst
  - bluefin/nautilus-python.bst
  - bluefin/alsa-utils.bst
  - bluefin/ddcutil.bst
  # Desktop-only GTK settings editor (pulls in xcur2png for cursor previews).
  - bluefin/nwg-look.bst
