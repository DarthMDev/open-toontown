#!/usr/bin/env bash
# Install a pinned Panda3D 1.11 wheel for the native client build.
# archive.panda3d.org (the usual source of 1.11 dev wheels) is unreliable, so use our own copy of the prebuilt wheels:
# https://github.com/lPuffyy/panda3d-darth/releases/tag/native-wheels-v1 (byte-for-byte copies of the ones Darth published at
# https://github.com/DarthMDev/panda3d-darth/releases/tag/mac-build-test-4), verified by SHA-256.
# usage: native/install-panda3d.sh <linux64|macos-arm64|win64>
set -euo pipefail
plat="${1:?platform: linux64 | macos-arm64 | win64}"
base="https://github.com/lPuffyy/panda3d-darth/releases/download/native-wheels-v1"
case "$plat" in
  linux64)     whl="panda3d-1.11.0-cp311-cp311-linux_x86_64.whl";      sha="30c1ab3873dcf071326b2d3fdb4352c342523b29de1e49d2985d48a346bbb5e6" ;;
  macos-arm64) whl="panda3d-1.11.0-cp311-cp311-macosx_11_0_arm64.whl"; sha="e851e7a7092b70d916ab9c464a5774a24c2c34c3eb6a62f3eb857e30216dbcd3" ;;
  win64)       whl="panda3d-1.11.0-cp311-cp311-win_amd64.whl";         sha="6179a654565b67a25d851a6f49764eae6efb5555ddd2e43082861cf9e3ea0439" ;;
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
