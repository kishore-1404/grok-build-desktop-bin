# SPDX-License-Identifier: 0BSD
# Maintainer: kishore-1404 <156505573+kishore-1404@users.noreply.github.com>
pkgname=grok-build-desktop-bin
# BEGIN signed APT release
pkgver=3.34.14
pkgrel=1
_deb_sha256='bf71b413cd5ac66c137f209b07a4aecf2d5582af6f20c6e0c0fc2ffaa2249397'
_deb_build='7150af14776f93fecc5aa6e07b0ad37930f6e921'
# END signed APT release
pkgdesc='Grok Build (formerly Cursor), the AI coding IDE (official desktop binary)'
arch=('x86_64')
url='https://cursor.com/download'
license=('LicenseRef-Proprietary')
depends=(
  'alsa-lib' 'at-spi2-core' 'bash' 'ca-certificates' 'cairo' 'curl' 'dbus'
  'desktop-file-utils' 'expat' 'glib2' 'glibc' 'gtk3' 'hicolor-icon-theme'
  'libcups' 'libdrm' 'libgcc' 'libstdc++' 'libx11' 'libxcb' 'libxcomposite' 'libxdamage' 'libxext'
  'libxfixes' 'libxkbcommon' 'libxkbfile' 'libxrandr' 'mesa' 'nspr' 'nss' 'pango'
  'shared-mime-info' 'systemd-libs' 'which' 'xdg-utils'
)
makedepends=('libarchive')
optdepends=(
  'git: source control integration'
  'gtk4: optional GTK 4 integration'
  'libsecret: system keyring integration'
  'vulkan-icd-loader: Vulkan graphics support'
  'xdg-desktop-portal: native desktop portals'
)
provides=('cursor' 'grok-build-desktop')
conflicts=('cursor' 'cursor-bin' 'cursor-appimage' 'grok-build-desktop' 'spacex-grok-build')
options=('!strip' '!debug')
_deb="cursor_${pkgver}_amd64.deb"
source=("https://downloads.cursor.com/production/${_deb_build}/linux/x64/deb/amd64/deb/${_deb}")
noextract=("${_deb}")
sha256sums=("${_deb_sha256}")

package() {
  # Extract the upstream application and desktop integration. The DEB's control
  # scripts and distribution-specific policy files are outside this selection.
  (
    set -o pipefail
    bsdtar -xOf "${srcdir}/${_deb}" data.tar.xz |
      bsdtar -xpf - --no-same-owner --no-acls --no-xattrs --no-fflags -C "${pkgdir}" \
        ./usr/share/cursor ./usr/share/applications ./usr/share/bash-completion \
        ./usr/share/appdata ./usr/share/mime ./usr/share/pixmaps ./usr/share/zsh
  )

  local appdir="${pkgdir}/usr/lib/grok-build"
  local sharedir="${pkgdir}/usr/share"
  local sandbox="${appdir}/chrome-sandbox"
  local cli desktop
  install -d "${pkgdir}/usr/lib"
  mv "${sharedir}/cursor" "${appdir}"
  if [[ ! -f $sandbox || -L $sandbox || ! -x $appdir/grokbuild ||
        ! -x $appdir/bin/grok-build || ! -x $appdir/bin/cursor ||
        ! -s $appdir/resources/app/LICENSE.txt || ! -s $appdir/LICENSES.chromium.html ||
        ! -s $sharedir/pixmaps/co.anysphere.cursor.png ]]; then
    printf '%s\n' 'Unexpected upstream Grok Build application layout' >&2
    return 1
  fi

  # Preserve the upstream root-owned Chromium fallback when user namespaces
  # are unavailable. No other application file may carry set-ID bits.
  if [[ -n $(find "${pkgdir}" -type f -perm /6000 ! -path "${sandbox}" -print -quit) ]]; then
    printf '%s\n' 'Unexpected set-ID file in the Grok Build payload' >&2
    return 1
  fi
  chown 0:0 "${sandbox}"
  chmod 4755 "${sandbox}"

  install -d "${pkgdir}/usr/bin"
  ln -s ../lib/grok-build/bin/grok-build "${pkgdir}/usr/bin/grok-build"
  ln -s ../lib/grok-build/bin/cursor "${pkgdir}/usr/bin/cursor"

  # The native DEB delegates installations to a package manager. Suppress
  # in-app update checks on GUI and local CLI launches; keep remote CLI routing.
  for cli in "${appdir}/bin/grok-build" "${appdir}/bin/cursor"; do
    if [[ $(grep -Ec '^[[:space:]]+ELECTRON_RUN_AS_NODE=1 "\$ELECTRON" "\$CLI" "\$@"$' "${cli}") != 1 ]]; then
      printf 'Unexpected upstream launcher layout in %s\n' "${cli}" >&2
      return 1
    fi
    sed -E -i \
      -e 's|^([[:space:]]+ELECTRON_RUN_AS_NODE=1 "\$ELECTRON" "\$CLI") "\$@"$|\1 --disable-updates "$@"|' \
      -e 's|^([[:space:]]+VSCODE_PATH=)"/usr/share/cursor"$|\1"/usr/lib/grok-build"|' \
      "${cli}"
  done

  for desktop in cursor.desktop cursor-url-handler.desktop; do
    desktop="${sharedir}/applications/${desktop}"
    grep -q '^Exec=/usr/share/cursor/grokbuild ' "${desktop}"
    sed -i 's|^Exec=/usr/share/cursor/grokbuild |Exec=/usr/lib/grok-build/grokbuild --disable-updates |' "${desktop}"
    chmod 0644 "${desktop}"
  done

  mv "${sharedir}/appdata" "${sharedir}/metainfo"
  mv "${sharedir}/zsh/vendor-completions" "${sharedir}/zsh/site-functions"

  install -d "${sharedir}/licenses/${pkgname}"
  ln -s ../../../lib/grok-build/resources/app/LICENSE.txt "${sharedir}/licenses/${pkgname}/LICENSE"
  ln -s ../../../lib/grok-build/LICENSES.chromium.html "${sharedir}/licenses/${pkgname}/LICENSES.chromium.html"
}
