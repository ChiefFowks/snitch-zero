#!/usr/bin/env bash
# Build the CardputerZero store package: dist/snitchzero_<ver>-<rev>_arm64.deb
# Mirrors the layout of the official AppBuilder scripts/pack-deb.sh:
#   /usr/share/APPLaunch/applications/snitchzero.desktop
#   /usr/share/APPLaunch/bin/snitchzero              (launcher script)
#   /usr/share/APPLaunch/apps/snitchzero/snitchzero/ (the Python package)
#   /usr/share/APPLaunch/share/images/snitchzero.png (launcher icon)
# Needs only bash, python3 and dpkg-deb. Pure Python, so it builds on any machine.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_DIR="$ROOT/packaging"
OUT_DIR="${1:-$ROOT/dist}"
# shellcheck disable=SC1091
source "$PKG_DIR/meta.env"

if [[ "$PKG_MAINTAINER" == *"@MAINTAINER@"* || "$PKG_HOMEPAGE" == *"@SOURCE_REPO@"* ]]; then
    echo "error: fill in PKG_MAINTAINER and PKG_HOMEPAGE in packaging/meta.env first" >&2
    exit 1
fi

PREFIX=/usr/share/APPLaunch
APP_DIR="$PREFIX/apps/$PKG_NAME"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
chmod 0755 "$STAGE"

echo "-- compile check"
python3 -m py_compile "$ROOT"/snitchzero/*.py "$ROOT"/snitchzero/ui/*.py

echo "-- stage"
mkdir -p "$STAGE/DEBIAN" "$STAGE$PREFIX/applications" "$STAGE$PREFIX/bin" \
         "$STAGE$PREFIX/share/images" "$STAGE$APP_DIR"
( cd "$ROOT" && find snitchzero -type f \( -name '*.py' -o -name '*.json' \) -not -path '*/__pycache__/*' \
    -exec install -D -m 0644 {} "$STAGE$APP_DIR/{}" \; )
install -m 0755 "$PKG_DIR/launcher.sh" "$STAGE$PREFIX/bin/$PKG_NAME"
install -m 0644 "$PKG_DIR/icon.png" "$STAGE$PREFIX/share/images/$PKG_NAME.png"

cat > "$STAGE$PREFIX/applications/$PKG_NAME.desktop" <<EOF
[Desktop Entry]
Name=$APP_NAME
Exec=$APP_EXEC
Terminal=$APP_TERMINAL
Sysplause=true
Icon=$APP_ICON
Type=Application
EOF

SIZE_KB=$(du -sk "$STAGE" | cut -f1)
{
    echo "Package: $PKG_NAME"
    echo "Version: $PKG_VERSION-$PKG_REVISION"
    echo "Architecture: arm64"
    echo "Maintainer: $PKG_MAINTAINER"
    echo "Section: APPLaunch"
    echo "Priority: optional"
    echo "Homepage: $PKG_HOMEPAGE"
    echo "Installed-Size: $SIZE_KB"
    echo "Depends: $PKG_DEPENDS"
    [[ -n "${PKG_RECOMMENDS:-}" ]] && echo "Recommends: $PKG_RECOMMENDS"
    echo "Description: $PKG_DESC"
} > "$STAGE/DEBIAN/control"
install -m 0755 "$PKG_DIR/postinst" "$STAGE/DEBIAN/postinst"

mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/${PKG_NAME}_${PKG_VERSION}-${PKG_REVISION}_arm64.deb"
dpkg-deb --root-owner-group -b "$STAGE" "$OUT" >/dev/null
echo "-- built: $OUT"
dpkg-deb --info "$OUT" | sed -n '/Package:/,$p'
