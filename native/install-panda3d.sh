#!/usr/bin/env bash
# Install a pinned Panda3D 1.11 wheel for the native client build from toontown-archipelago/panda3d:
# https://github.com/toontown-archipelago/panda3d/releases/tag/v9.3, verified by SHA-256.
# usage: native/install-panda3d.sh <linux64|macos-arm64|win64>
set -euo pipefail
plat="${1:?platform: linux64 | macos-arm64 | win64}"
base="https://github.com/toontown-archipelago/panda3d/releases/download/v9.3"
case "$plat" in
  linux64)     whl="panda3d-1.11.0-cp311-cp311-linux_x86_64.whl";      sha="e0439e7048837999e703a05bd0ab97381e3898959596758727a568add9bc4d2a" ;;
  macos-arm64) whl="panda3d-1.11.0-cp311-cp311-macosx_11_0_arm64.whl"; sha="6befd16f27a14e65a719ed54b3b16315a461cc92c02bf4e41eb1738ac0793247" ;;
  win64)       whl="panda3d-1.11.0-cp311-cp311-win_amd64.whl";         sha="e7d6b8a06496ec2bde2e065ff53ea7c56032b22714b09fa54f769fe2911d6d9e" ;;
  *) echo "unknown platform: $plat" >&2; exit 2 ;;
esac
dir="$(mktemp -d)"
curl -fsSL --retry 5 --retry-delay 5 -o "$dir/$whl" "$base/$whl"
python - "$dir/$whl" "$sha" <<'PY'
import hashlib, sys
got = hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest()
if got != sys.argv[2]:
    sys.exit('Panda3D wheel checksum mismatch: %s' % got)
print('Panda3D wheel checksum OK')
PY
python -m pip install "$dir/$whl"
