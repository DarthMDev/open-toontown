"""Fetch and verify the archived iOS runtime and native dependency sources."""
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import urllib.request

# Panda3D v1.10.11 resolves to d66ef59ecc0ca1078e2dc9629984f9d08bfee806.
# Both host and iOS ODE use the same source and double-precision ABI.
SOURCES = (
    ("panda", "https://codeload.github.com/panda3d/panda3d/tar.gz/refs/tags/v1.10.11",
     "192b95135f91a1db493a839f9438207c8b51d2209d3a1d3b5f050c39931c4cd8", "panda3d", True),
    ("python-ios", "https://github.com/beeware/Python-Apple-support/releases/download/3.10-b14/Python-3.10-iOS-support.b14.tar.gz",
     "a6da479a67be74569813af77179dc8ac83a5e685324408110bfc04632166e404", "pysup", False),
    ("ode", "https://codeload.github.com/odedevs/ode/tar.gz/a5fc0bc282703ab34d7d3d2500bafae7428eeaa9",
     "a1c201c2804c3136878b82697ef1263406d21b7fab96c37bfe2434ba0f718b46", "depsrc/ode", True),
    ("libpng", "https://codeload.github.com/pnggroup/libpng/tar.gz/refs/tags/v1.6.44",
     "0ef5b633d0c65f780c4fced27ff832998e71478c13b45dfb6e94f23a82f64f7c", "depsrc/libpng", True),
    ("freetype", "https://codeload.github.com/freetype/freetype/tar.gz/refs/tags/VER-2-13-3",
     "bc5c898e4756d373e0d991bab053036c5eb2aa7c0d5c67e8662ddc6da40c4103", "depsrc/freetype", True),
    ("libjpeg", "https://www.ijg.org/files/jpegsrc.v9f.tar.gz",
     "04705c110cb2469caa79fb71fba3d7bf834914706e9641a4589485c1f832565b", "depsrc/libjpeg", True),
    ("libogg", "https://github.com/xiph/ogg/releases/download/v1.3.5/libogg-1.3.5.tar.gz",
     "0eb4b4b9420a0f51db142ba3f9c64b333f826532dc0f48c6410ae51f4799b664", "depsrc/libogg", True),
    ("libvorbis", "https://github.com/xiph/vorbis/releases/download/v1.3.7/libvorbis-1.3.7.tar.gz",
     "0e982409a9c3fc82ee06e08205b1355e5c6aa4c36bca58146ef399621b0ce5ab", "depsrc/libvorbis", True),
    ("openssl", "https://github.com/openssl/openssl/releases/download/openssl-3.3.2/openssl-3.3.2.tar.gz",
     "2e8a40b01979afe8be0bbfb3de5dc1c6709fedb46d6c89c10da114ab5fc3d281", "depsrc/openssl", True),
)


def fetch(root, names=None):
    root = Path(root).resolve()
    cache = root / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    for name, url, digest, dest, strip_root in SOURCES:
        if names is not None and name not in names:
            continue
        archive = cache / (name + ".tar.gz")
        if not archive.exists():
            part = archive.with_suffix(".part")
            with urllib.request.urlopen(url, timeout=60) as src, part.open("wb") as out:
                shutil.copyfileobj(src, out)
            part.replace(archive)
        with archive.open("rb") as f:
            actual = hashlib.sha256(f.read()).hexdigest()
        if actual != digest:
            raise RuntimeError("Source checksum mismatch: " + name)
        target = root / dest
        stamp = target / ".source-sha256"
        if stamp.is_file() and stamp.read_text().strip() == digest:
            continue
        if target.exists():
            raise RuntimeError("Remove stale build source directory before rebuilding: " + str(target))
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            with tarfile.open(archive) as tar:
                tar.extractall(tmp, filter="data")
            unpacked = list(Path(tmp).iterdir())
            source = unpacked[0] if strip_root and len(unpacked) == 1 and unpacked[0].is_dir() else Path(tmp)
            shutil.copytree(source, target)
        stamp.write_text(digest + "\n")
        print("Verified", name, flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    parser.add_argument("--only", nargs="+", choices=[s[0] for s in SOURCES])
    args = parser.parse_args()
    fetch(args.root, args.only)
