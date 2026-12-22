#!/usr/bin/env bash
# Assemble the optional native client. Browser/PWA remains the recommended route.
set -euo pipefail
REPO="$1"
PYXC="$2"
PYINC="$3"
W="${IOS_BUILD_DIR:-$REPO/ios/build}"
PYTHON="${PYTHON:-python3}"
SDK=$(xcrun --sdk iphoneos --show-sdk-path)
APP="$W/out/TTAnywhereNative.app"
"$PYTHON" "$REPO/ios/panda_ios/engine_fingerprint.py" check "$W/panda3d/built-ios"
rm -rf "$W/out"
mkdir -p "$APP/Frameworks" "$APP/python/lib/python3.10/lib-dynload" "$APP/app/panda3d" "$W/out/gen"
for f in libpandaode.1.10.dylib libpandagles.dylib libp3openal_audio.dylib; do
  test -s "$W/panda3d/built-ios/lib/$f" || { echo "Missing required native library: $f" >&2; exit 1; }
done
compgen -G "$W/panda3d/built-ios/panda3d/ode*.so" > /dev/null || { echo "Missing real ODE bindings" >&2; exit 1; }
cp -R "$PYXC/Python.framework" "$APP/Frameworks/"
cp -R "$W/pysup/Python.xcframework/lib/python3.10/." "$APP/python/lib/python3.10/"
cp "$PYXC/lib-arm64/python3.10/"*.py "$APP/python/lib/python3.10/"
DYNLOAD_DIR="$PYXC/lib-arm64/python3.10/lib-dynload"
for f in "$DYNLOAD_DIR"/*.so; do
  b=$(basename "$f")
  cp "$f" "$APP/Frameworks/ext_${b%%.*}.dylib"
done
cp "$W"/panda3d/built-ios/lib/*.1.10.dylib "$APP/Frameworks/"
cp "$W/panda3d/built-ios/lib/libpandagles.dylib" "$APP/Frameworks/"
cp "$W/panda3d/built-ios/lib/libp3openal_audio.dylib" "$APP/Frameworks/"
for f in "$W"/panda3d/built-ios/panda3d/*.so; do
  b=$(basename "$f")
  cp "$f" "$APP/Frameworks/pymod_${b%%.*}.dylib"
done
cp "$REPO/ios/panda_ios/ios_bootstrap.py" "$REPO/ios/panda_ios/ios_game.py" "$REPO/ios/panda_ios/runtime_check.py" "$APP/app/"
cp "$REPO/ios/panda_ios/device.py" "$REPO/ios/panda_ios/ios_hd.py" "$REPO/native/hd_textures.py" "$APP/app/"
cp "$REPO/ios/panda_ios/website_news.py" "$APP/app/website_news.py"
cp "$W/panda3d/built-host/panda3d/__init__.py" "$APP/app/panda3d/"
cp -R "$W/panda3d/built-host/direct" "$APP/app/direct"
# Keep Direct's task/showbase code matched to the 1.10 engine. Only the Astron
# distributed layer comes from the current server overlay (which also has 1.11 code).
cp -R "$REPO/docker/overlay/direct/distributed/." "$APP/app/direct/distributed/"
cp -R "$REPO/ios/panda_ios/tta_native" "$REPO/ios/panda_ios/vendor" "$APP/app/"
cp "$REPO/ios/panda_ios/tta_native/settings-spec.json" "$APP/settings-spec.json"
"$PYTHON" "$REPO/ios/panda_ios/stage_website_assets.py"
mkdir -p "$APP/ui_bundled"
cp "$REPO/ios/panda_ios/ui_bundled/ToonDisplay.ttf" "$REPO/ios/panda_ios/ui_bundled/background.jpg" "$APP/ui_bundled/"
cp -R "$REPO/ios/panda_ios/ui_bundled/website" "$APP/ui_bundled/website"
cp "$REPO/ios/panda_ios/cacert.pem" "$APP/app/cacert.pem"
cp "$REPO/LICENSE" "$APP/LICENSE.txt"
cp "$REPO/ios/panda_ios/THIRD_PARTY_NOTICES.md" "$APP/THIRD_PARTY_NOTICES.md"
cp "$W/depsrc/ode/LICENSE-BSD.TXT" "$APP/LICENSE-ODE.txt"
# Escape build-time server values as string literals rather than interpolating source.
"$PYTHON" - "$W/out/gen/app_config.h" <<'CONFIG'
import json, os, sys
from pathlib import Path
server = os.environ.get('APP_RESOURCE_SERVER', 'https://toontown.puffsco.com').rstrip('/')
Path(sys.argv[1]).write_text('#define RESOURCE_SERVER @' + json.dumps(server) + '\n#define GAME_SERVER @"-"\n#define APP_FLAVOR_TTA 1\n')
CONFIG
cat > "$APP/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>TTAnywhere</string>
<key>CFBundleIdentifier</key><string>com.puffsco.toontownanywhere.native</string>
<key>CFBundleName</key><string>Toontown: Anywhere Native</string>
<key>CFBundleDisplayName</key><string>TT: Native</string>
<key>CFBundleIcons</key><dict><key>CFBundlePrimaryIcon</key><dict><key>CFBundleIconFiles</key><array><string>AppIcon60x60</string></array><key>CFBundleIconName</key><string>AppIcon</string></dict></dict>
<key>CFBundleShortVersionString</key><string>0.1</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>MinimumOSVersion</key><string>15.0</string>
<key>UIDeviceFamily</key><array><integer>1</integer><integer>2</integer></array>
<key>UIRequiredDeviceCapabilities</key><array><string>arm64</string></array>
<key>UILaunchScreen</key><dict/>
<key>UIApplicationSceneManifest</key><dict><key>UIApplicationSupportsMultipleScenes</key><false/><key>UISceneConfigurations</key><dict><key>UIWindowSceneSessionRoleApplication</key><array><dict><key>UISceneConfigurationName</key><string>Default Configuration</string><key>UISceneDelegateClassName</key><string>SceneDelegate</string></dict></array></dict></dict>
<key>NSLocalNetworkUsageDescription</key><string>Connects to your Toontown server and downloads game files from it.</string>
<key>UIFileSharingEnabled</key><true/>
<key>LSSupportsOpeningDocumentsInPlace</key><true/>
<key>UIStatusBarHidden</key><true/>
<key>UIRequiresFullScreen</key><true/>
<key>CADisableMinimumFrameDurationOnPhone</key><true/>
<key>UISupportedInterfaceOrientations</key><array><string>UIInterfaceOrientationLandscapeRight</string><string>UIInterfaceOrientationLandscapeLeft</string></array>
<key>UISupportedInterfaceOrientations~ipad</key><array><string>UIInterfaceOrientationLandscapeRight</string><string>UIInterfaceOrientationLandscapeLeft</string></array>
</dict></plist>
PLIST


/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString ${APP_VERSION:-0.1.0}" "$APP/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion ${APP_BUILD:-1}" "$APP/Info.plist"
"$PYTHON" "$REPO/ios/panda_ios/make_icon.py" "$APP"
xcrun --sdk iphoneos clang -arch arm64 -isysroot "$SDK" -miphoneos-version-min=15.0 -fobjc-arc -Wno-deprecated-declarations \
  -I "$PYINC" -I "$W/out/gen" "$REPO/ios/panda_ios/main.m" -F "$PYXC" \
  -framework Python -framework UIKit -framework Foundation -framework QuartzCore -framework CoreGraphics \
  -framework CoreText -framework Security -framework AVFoundation -framework OpenAL \
  -Wl,-rpath,@executable_path/Frameworks -o "$APP/TTAnywhere"
"$PYTHON" "$REPO/ios/panda_ios/validate_app.py" "$APP"
mkdir -p "$W/out/Payload"
cp -R "$APP" "$W/out/Payload/"
(cd "$W/out" && zip -qr TTAnywhereNative.ipa Payload)
echo "Unsigned native IPA: $W/out/TTAnywhereNative.ipa"
