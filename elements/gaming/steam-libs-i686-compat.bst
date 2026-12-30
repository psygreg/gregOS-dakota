# Small compatibility symlinks and ld.so configuration for the 32-bit host
# runtime slice used by Nix Steam, 32-bit games, and Valve's legacy client
# packages.
kind: manual

build-depends:
- core/sandbox-tools.bst
- freedesktop-sdk.bst:bootstrap/bash.bst
- freedesktop-sdk.bst:bootstrap/coreutils.bst

variables:
  # Symlinks only; the fdsdk stripper isn't staged in this sandbox.
  strip-binaries: ''

config:
  install-commands:
  - |
    mkdir -p "%{install-root}/usr/lib/i386-linux-gnu"
    ln -sfn libbz2.so.1 "%{install-root}/usr/lib/i386-linux-gnu/libbz2.so.1.0"

    # Vulkan manifest discovery link. The i686 vulkan-icd-loader searches
    # %{libdir}/GL/vulkan/icd.d via EXTRASYSCONFDIR; on x86_64 the mesa
    # extension glue provides GL/vulkan, but nothing creates it for the
    # i386 tree, so 32-bit ICDs would go undiscovered without this.
    mkdir -p "%{install-root}/usr/lib/i386-linux-gnu/GL"
    ln -sfn default/vulkan "%{install-root}/usr/lib/i386-linux-gnu/GL/vulkan"

    # Steam's pressure-vessel (steam-runtime-tools) enumerates Vulkan ICDs on
    # standard Khronos XDG paths (/etc/vulkan/icd.d, /usr/share/vulkan/icd.d)
    # and does not know about the i686 loader's compiled-in EXTRASYSCONFDIR.
    # Since compat-vulkan-link.bst symlinks /usr/share/vulkan/icd.d to the
    # x86_64 GL tree, expose the i686 manifests under /etc/vulkan/icd.d so
    # pressure-vessel imports 32-bit Vulkan drivers into the container.
    mkdir -p "%{install-root}/etc/vulkan/icd.d"
    for icd in intel_hasvk_icd.i686.json intel_icd.i686.json lvp_icd.i686.json nouveau_icd.i686.json radeon_icd.i686.json virtio_icd.i686.json; do
      ln -sfn "/usr/lib/i386-linux-gnu/GL/default/lib/vulkan/icd.d/${icd}" \
        "%{install-root}/etc/vulkan/icd.d/${icd}"
    done

    # Keep the host 32-bit library directories visible to ldconfig even
    # without the retired native Steam bootstrap; Nix Steam pressure-vessel
    # and native 32-bit binaries discover the host compatibility set this way.
    install -Dm644 /dev/null "%{install-root}/etc/ld.so.conf.d/00-i386-linux-gnu.conf"
    cat > "%{install-root}/etc/ld.so.conf.d/00-i386-linux-gnu.conf" <<'EOF'
    /usr/lib/i386-linux-gnu/GL/default/lib
    /usr/lib/i386-linux-gnu
    EOF

public:
  bst:
    split-rules:
      runtime:
        (>):
        - /usr/lib/i386-linux-gnu/libbz2.so.1.0
        - /usr/lib/i386-linux-gnu/GL/vulkan
        - /etc/vulkan/icd.d/**
        - /etc/ld.so.conf.d/**
