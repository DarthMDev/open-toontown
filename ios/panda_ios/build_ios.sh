#!/usr/bin/env bash
# Build native engine dependencies, the iOS Panda3D stage, and an unsigned IPA.
set -euo pipefail
REPO=$(cd "$(dirname "$0")/../.." && pwd)
W="${IOS_BUILD_DIR:-$REPO/ios/build}"
PYTHON="${PYTHON:-python3}"
JOBS="${JOBS:-4}"
export JOBS
mkdir -p "$W"
W=$(cd "$W" && pwd)
DEPS="$W/ios-deps"
"$PYTHON" "$REPO/ios/panda_ios/fetch_sources.py" "$W"
"$PYTHON" "$REPO/ios/panda_ios/patch_sources.py" "$W/panda3d"
SDK=$(xcrun --sdk iphoneos --show-sdk-path)

build_dep() {
  local name="$1"
  shift
  cmake -S "$W/depsrc/$name" -B "$W/depsrc/$name/build-ios" \
    -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT="$SDK" -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DCMAKE_OSX_DEPLOYMENT_TARGET=15.0 -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$DEPS" -DCMAKE_INSTALL_LIBDIR=lib \
    -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 "$@" > "$W/dep_$name.log" 2>&1
  cmake --build "$W/depsrc/$name/build-ios" --parallel "$JOBS" >> "$W/dep_$name.log" 2>&1
  cmake --install "$W/depsrc/$name/build-ios" >> "$W/dep_$name.log" 2>&1
}
build_dep libpng -DPNG_SHARED=OFF -DPNG_STATIC=ON -DPNG_TESTS=OFF -DPNG_TOOLS=OFF -DPNG_FRAMEWORK=OFF
build_dep freetype -DFT_DISABLE_BZIP2=ON -DFT_DISABLE_BROTLI=ON -DFT_DISABLE_HARFBUZZ=ON -DFT_DISABLE_PNG=ON
build_dep libogg -DINSTALL_DOCS=OFF
build_dep libvorbis -DCMAKE_PREFIX_PATH="$DEPS" -DOGG_ROOT="$DEPS" \
  -DCMAKE_FIND_ROOT_PATH_MODE_LIBRARY=BOTH -DCMAKE_FIND_ROOT_PATH_MODE_INCLUDE=BOTH
build_dep ode -DODE_DOUBLE_PRECISION=ON -DODE_WITH_DEMOS=OFF -DODE_WITH_TESTS=OFF

(cd "$W/depsrc/openssl"
 ./Configure ios64-xcrun no-shared no-tests no-apps no-ui-console no-dso no-engine no-async \
   -miphoneos-version-min=15.0 --prefix="$DEPS" --openssldir="$DEPS/ssl"
 make -j"$JOBS" build_libs
 make install_dev) > "$W/dep_openssl.log" 2>&1
(cd "$W/depsrc/libjpeg"
 ./configure --host=aarch64-apple-darwin --prefix="$DEPS" --disable-shared --enable-static \
   CC="$(xcrun --sdk iphoneos -f clang)" \
   CFLAGS="-arch arm64 -isysroot $SDK -miphoneos-version-min=15.0 -fPIC -O2"
 make -j"$JOBS"
 make install) > "$W/dep_libjpeg.log" 2>&1

# Generate bindings with host ODE headers of exactly the same version/precision.
HOST_ODE="$W/host-ode"
cmake -S "$W/depsrc/ode" -B "$W/depsrc/ode/build-host" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$HOST_ODE" \
  -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
  -DODE_DOUBLE_PRECISION=ON -DODE_WITH_DEMOS=OFF -DODE_WITH_TESTS=OFF \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 > "$W/dep_ode_host.log" 2>&1
cmake --build "$W/depsrc/ode/build-host" --parallel "$JOBS" >> "$W/dep_ode_host.log" 2>&1
cmake --install "$W/depsrc/ode/build-host" >> "$W/dep_ode_host.log" 2>&1
OSSL_HOST=$(brew --prefix openssl@3)
JPEG_HOST=$(brew --prefix jpeg-turbo)
PY_HOST_INC=$("$PYTHON" -c 'import os, sysconfig; print(os.path.dirname(sysconfig.get_path("include")))')
PY_HOST_LIB=$("$PYTHON" -c 'import sysconfig; print(sysconfig.get_config_var("LIBDIR"))')
(cd "$W/panda3d"
 PATH="$HOST_ODE/bin:$PATH" "$PYTHON" makepanda/makepanda.py --nothing \
   --use-python --use-zlib --use-png --use-jpeg --use-freetype --use-direct \
   --use-openal --use-vorbis --use-openssl --use-ode \
   --openssl-incdir="$OSSL_HOST/include" --openssl-libdir="$OSSL_HOST/lib" \
   --jpeg-incdir="$JPEG_HOST/include" --jpeg-libdir="$JPEG_HOST/lib" \
   --python-incdir="$PY_HOST_INC" --python-libdir="$PY_HOST_LIB" \
   --ode-incdir="$HOST_ODE/include" --ode-libdir="$HOST_ODE/lib" \
   --use-pandaphysics --use-pandafx --use-pandaparticlesystem \
   --threads "$JOBS" --verbose --outputdir built-host) > "$W/host_verbose.log" 2>&1
PYXC="$W/pysup/Python.xcframework/ios-arm64"
PYINC="$PYXC/include/python3.10"
"$PYTHON" "$REPO/ios/panda_ios/replay.py" "$W/host_verbose.log" "$W/panda3d" "$PYINC" "$DEPS" > "$W/replay.log" 2>&1
"$PYTHON" "$REPO/ios/panda_ios/engine_fingerprint.py" write "$W/panda3d/built-ios"
if [ "${IOS_STAGE_ONLY:-0}" = 1 ]; then exit 0; fi
"$PYTHON" "$REPO/ios/panda_ios/sync_tta.py" "$REPO"
IOS_BUILD_DIR="$W" bash "$REPO/ios/panda_ios/assemble_app.sh" "$REPO" "$PYXC" "$PYINC" > "$W/assemble.log" 2>&1
echo "Built $W/out/TTAnywhereNative.ipa"
