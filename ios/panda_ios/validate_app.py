"""Reject incomplete or host-linked native app bundles before creating an IPA."""
from pathlib import Path
import plistlib
import subprocess
import sys


def validate(app):
    app = Path(app)
    info = plistlib.loads((app / "Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != "com.puffsco.toontownanywhere.native":
        raise RuntimeError("Native bundle must not replace the web wrapper")
    required = ("TTAnywhere", "Frameworks/Python.framework/Python",
                "Frameworks/pymod_core.dylib", "Frameworks/pymod_direct.dylib",
                "Frameworks/pymod_ode.dylib", "Frameworks/libpandaode.1.10.dylib",
                "Frameworks/libpandagles.dylib", "Frameworks/libp3openal_audio.dylib",
                "Frameworks/ext__ssl.dylib", "Frameworks/ext__socket.dylib",
                "app/direct/distributed/AstronClientRepository.py", "app/tta_native/auth.py",
                "app/tta_native/settings-spec.json", "app/website_news.py", "app/ios_hd.py", "app/hd_textures.py",
                "ui_bundled/website/tta-login-bg.jpg", "ui_bundled/website/tta-install-movie.mp4",
                "ui_bundled/website/tta-play-U.png", "ui_bundled/website/news.json", "python/lib/python3.10/encodings/__init__.py")
    for name in required:
        if not (app / name).is_file() or not (app / name).stat().st_size:
            raise RuntimeError("Required app file missing: " + name)
    from stage_website_assets import ASSETS
    import hashlib
    for name, expected in ASSETS.items():
        actual = hashlib.sha256((app / "ui_bundled/website" / name).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError("Incorrect website asset bundled: " + name)
    if (app / "ui_bundled/launcher").exists():
        raise RuntimeError("Obsolete launcher assets must not be bundled")
    binaries = [app / "TTAnywhere", app / "Frameworks/Python.framework/Python"]
    binaries.extend((app / "Frameworks").glob("*.dylib"))
    for binary in binaries:
        build = subprocess.check_output(["xcrun", "vtool", "-show-build", str(binary)], text=True)
        if "platform IOS\n" not in build or "IOSSIMULATOR" in build:
            raise RuntimeError("Binary is not built for an iOS device: " + str(binary))
        linked = subprocess.check_output(["xcrun", "otool", "-L", str(binary)], text=True)
        # The first dependency is the binary's own install name, not a load command.
        dependencies = linked.splitlines()[2:] if binary.suffix == ".dylib" else linked.splitlines()[1:]
        for line in dependencies:
            name = line.strip().split(" (", 1)[0]
            if name.startswith(("/System/Library/", "/usr/lib/")):
                continue
            if name.startswith("@rpath/") and (app / "Frameworks" / name[7:]).is_file():
                continue
            if name.startswith("@loader_path/") and (binary.parent / name[13:]).is_file():
                continue
            # The Python framework's own identifier is also reported by otool.
            if name == "@rpath/Python.framework/Python":
                continue
            raise RuntimeError("Unbundled dependency %s in %s" % (name, binary.name))
    print("Validated native iOS app, ODE bindings, and bundled dependencies")


if __name__ == "__main__":
    validate(sys.argv[1])
