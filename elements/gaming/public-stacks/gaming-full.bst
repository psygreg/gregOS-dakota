# Public gaming stack: host runtime support, Gaming Mode session scaffolding,
# and Dakota's curated non-Steam launcher/tool Flatpak preinstalls. Steam itself
# is installed by the user, not shipped by the image.
kind: stack

depends:
  - gaming/deps.bst
