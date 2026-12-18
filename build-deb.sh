#!/usr/bin/env bash
# Gera dist/UbuntuOCR-<build>-linux-amd64.deb
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(python3 -c "import sys; sys.path.insert(0, '$ROOT/src'); import ubuntuocr; print(ubuntuocr.__version__)")"
BUILD="$(python3 -c "import sys; sys.path.insert(0, '$ROOT/src'); import ubuntuocr; print(ubuntuocr.BUILD)")"
BUILD_NUM="${BUILD#build.}"
PKG="ubuntuocr"
ARCH="amd64"
OUT="$ROOT/dist/UbuntuOCR-${BUILD}-linux-${ARCH}.deb"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

echo "==> Montando pacote $PKG $VERSION ($BUILD)"

# Código
install -d "$STAGE/usr/lib/ubuntuocr/ubuntuocr"
install -m 644 "$ROOT"/src/ubuntuocr/*.py "$STAGE/usr/lib/ubuntuocr/ubuntuocr/"
install -D -m 755 "$ROOT/bin/ubuntuocr" "$STAGE/usr/bin/ubuntuocr"

# Desktop + ícones
install -D -m 644 "$ROOT/data/ubuntuocr.desktop" "$STAGE/usr/share/applications/ubuntuocr.desktop"
install -D -m 644 "$ROOT/data/icons/ubuntuocr.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/ubuntuocr.svg"
# ícones da bandeja do sistema (normal, processando, sucesso, erro)
install -m 644 "$ROOT"/data/icons/ubuntuocr-tray*.svg "$STAGE/usr/share/icons/hicolor/scalable/apps/"
for size in 16 24 32 48 64 128 256 512; do
  dir="$STAGE/usr/share/icons/hicolor/${size}x${size}/apps"
  install -d "$dir"
  python3 - "$ROOT/data/icons/ubuntuocr.svg" "$dir/ubuntuocr.png" "$size" <<'PY'
import sys, gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
src, dst, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
GdkPixbuf.Pixbuf.new_from_file_at_size(src, size, size).savev(dst, "png", [], [])
PY
done

# Documentação
install -D -m 644 "$ROOT/README.md" "$STAGE/usr/share/doc/$PKG/README.md"
install -D -m 644 "$ROOT/CHANGELOG.md" "$STAGE/usr/share/doc/$PKG/CHANGELOG.md"
install -D -m 644 "$ROOT/LICENSE" "$STAGE/usr/share/doc/$PKG/copyright"

# Metadados Debian
install -d "$STAGE/DEBIAN"
SIZE_KB="$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)"
sed -e "s/@VERSION@/${VERSION}~build${BUILD_NUM}/" -e "s/@SIZE@/${SIZE_KB}/" -e "s/@ARCH@/${ARCH}/" \
  "$ROOT/packaging/control" > "$STAGE/DEBIAN/control"
install -m 755 "$ROOT/packaging/postinst" "$STAGE/DEBIAN/postinst"
install -m 755 "$ROOT/packaging/postrm" "$STAGE/DEBIAN/postrm"

mkdir -p "$ROOT/dist"
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "$OUT"
echo "==> Pacote gerado: $OUT"
dpkg-deb --info "$OUT" | sed -n '1,20p'
