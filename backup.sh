#!/usr/bin/env bash
# Faz backup do código-fonte atual em ../Backup/UbuntuOCR-<build>-linux-amd64.tar.gz
# Rode ANTES de cada modificação. Nunca sobrescreve um backup existente.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
BUILD="$(python3 -c "import sys; sys.path.insert(0, '$ROOT/src'); import ubuntuocr; print(ubuntuocr.BUILD)")"
DEST_DIR="$(dirname "$ROOT")/Backup"
DEST="$DEST_DIR/UbuntuOCR-${BUILD}-linux-amd64.tar.gz"
mkdir -p "$DEST_DIR"
if [ -e "$DEST" ]; then
  DEST="$DEST_DIR/UbuntuOCR-${BUILD}-linux-amd64-$(date +%Y%m%d-%H%M%S).tar.gz"
fi
tar --exclude='__pycache__' -czf "$DEST" -C "$(dirname "$ROOT")" "$(basename "$ROOT")"
echo "Backup criado: $DEST ($(du -h "$DEST" | cut -f1))"
