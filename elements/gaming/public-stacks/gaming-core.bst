# Public gaming stack: host-level runtime support only.
#
# Downstreams that want to choose their own app delivery can depend on this for
# gamescope, gaming sysctls, controller rules/data, Vulkan discovery,
# SDL/audio/input helper libraries, etc. without inheriting Dakota's non-Steam
# Flathub preinstall choices. Steam is not included; install it through your own
# package manager.
kind: stack

depends:
  - gaming/host-platform.bst
