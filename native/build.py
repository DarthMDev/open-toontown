"""Nuitka build and release-packaging script for the native Open Toontown: Anywhere client."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from native import CLIENT_VERSION  # noqa: E402

_SERVER_EXACT_NAMES = frozenset((
    'OTPInternalRepository',
    'ToontownInternalRepository',
    'ToontownAIRepository',
    'ToontownUDRepository',
    'AIStart',
    'UDStart',
    'ServiceStart',
))


def detect_platform():
    sys_name = sys.platform
    arch = platform.machine().lower()
    if sys_name == 'win32':
        return 'win64'
    if sys_name == 'darwin':
        return 'macos-arm64' if arch in ('arm64', 'aarch64') else 'macos-x64'
    return 'linux64'


def discover_server_only_modules(repo_root=REPO_ROOT):
    """Return dotted names of server-only (*AI, *UD, *Repository, *Start) modules to exclude."""
    excluded = []
    for pkg in ('otp', 'toontown'):
        pkg_dir = os.path.join(repo_root, pkg)
        if not os.path.isdir(pkg_dir):
            continue
        for root, dirs, files in os.walk(pkg_dir):
            dirs[:] = sorted(d for d in dirs if d != '__pycache__')
            for fname in sorted(files):
                if not fname.endswith('.py'):
                    continue
                stem = fname[:-3]
                if stem.endswith(('AI', 'UD')) or stem in _SERVER_EXACT_NAMES:
                    rel = os.path.relpath(os.path.join(root, fname), repo_root)
                    dotted = rel[:-3].replace(os.sep, '.')
                    if dotted.endswith('.__init__'):
                        dotted = dotted[:-9]
                    excluded.append(dotted)
    return sorted(set(excluded))


def build_nuitka_command(
    plat,
    output_dir,
    lto='no',
    console=False,
    python_exe=None,
    repo_root=REPO_ROOT,
):
    """Construct the Nuitka command line for compiling native/main.py."""
    python_exe = python_exe or sys.executable
    out_name = 'ToontownAnywhere.exe' if plat == 'win64' else 'ToontownAnywhere'
    cmd = [
        python_exe,
        '-m',
        'nuitka',
        '--standalone',
        '--assume-yes-for-downloads',
        '--lto=%s' % lto,
        '--output-dir=%s' % output_dir,
        '--output-filename=%s' % out_name,
        '--include-package=native',
        '--include-package=otpy',
        '--include-package=otp',
        '--include-package=toontown',
        '--include-package=direct',
        '--include-package=panda3d',
        '--include-package=websockets',
        '--include-package=certifi',
        '--include-package-data=panda3d',
        '--include-package-data=certifi',
    ]

    for rel in ('etc/Configrc.prc', 'etc/otp.dc', 'etc/toon.dc', 'etc/twhitelist.dat'):
        src = os.path.join(repo_root, rel)
        if os.path.isfile(src):
            cmd.append('--include-data-files=%s=%s' % (src, rel))

    for mod in discover_server_only_modules(repo_root):
        cmd.append('--nofollow-import-to=%s' % mod)

    if plat == 'win64' and not console:
        cmd.append('--windows-console-mode=disable')

    cmd.append(os.path.join(repo_root, 'native', 'main.py'))
    return cmd


def _package_dist(dist_dir, out_dir, archive_stem, plat):
    os.makedirs(out_dir, exist_ok=True)
    if plat == 'linux64':
        archive_path = os.path.join(out_dir, archive_stem + '.tar.gz')
        with tarfile.open(archive_path, 'w:gz') as tf:
            tf.add(dist_dir, arcname='ToontownAnywhere')
    else:
        archive_path = os.path.join(out_dir, archive_stem + '.zip')
        with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for root, _dirs, files in os.walk(dist_dir):
                for fname in sorted(files):
                    full = os.path.join(root, fname)
                    rel = os.path.relpath(full, dist_dir)
                    zf.write(full, arcname=os.path.join('ToontownAnywhere', rel))
    return archive_path


def write_manifest(archive_path, out_dir, plat, version, url='', sign_key_path=None):
    """Write <platform>.json (and <platform>.json.sig when sign_key_path is provided)."""
    sha = hashlib.sha256()
    with open(archive_path, 'rb') as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            sha.update(chunk)
    manifest = {
        'version': version,
        'platform': plat,
        'file': os.path.basename(archive_path),
        'size': os.path.getsize(archive_path),
        'sha256': sha.hexdigest(),
        'url': url or '',
    }
    data = json.dumps(manifest, indent=1, sort_keys=True).encode('utf-8')
    manifest_path = os.path.join(out_dir, '%s.json' % plat)
    with open(manifest_path, 'wb') as f:
        f.write(data)
    if sign_key_path:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        with open(sign_key_path, 'r', encoding='utf-8') as f:
            raw_hex = f.read().strip()
        key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(raw_hex))
        sig_path = manifest_path + '.sig'
        with open(sig_path, 'w', encoding='utf-8') as f:
            f.write(key.sign(data).hex())
    return manifest_path


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Build native client binary with Nuitka')
    parser.add_argument('--platform', default='auto', choices=('auto', 'win64', 'linux64', 'macos-arm64', 'macos-x64'))
    parser.add_argument('--version', default=CLIENT_VERSION)
    parser.add_argument('--lto', default='no', choices=('yes', 'no'))
    parser.add_argument('--output-dir', default=os.path.join(REPO_ROOT, 'dist', 'native'))
    parser.add_argument('--sign-key', default='', help='Path to hex Ed25519 private signing key')
    parser.add_argument('--url', default='', help='Download URL to embed in manifest')
    parser.add_argument('--console', action='store_true', help='Keep Windows console attached')
    parser.add_argument('--dry-run', action='store_true', help='Print Nuitka command and exit')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    plat = detect_platform() if args.platform == 'auto' else args.platform
    out_dir = os.path.abspath(args.output_dir)
    nuitka_out = os.path.join(out_dir, 'build-%s' % plat)
    cmd = build_nuitka_command(plat=plat, output_dir=nuitka_out, lto=args.lto, console=args.console)
    excluded = discover_server_only_modules()

    print('Platform:', plat)
    print('Version:', args.version)
    print('Excluded server modules:', len(excluded))
    print('Command:', ' '.join(cmd))

    if args.dry_run:
        return 0

    os.makedirs(nuitka_out, exist_ok=True)
    env = os.environ.copy()
    overlay = os.path.join(REPO_ROOT, 'docker', 'overlay')
    if os.path.isdir(overlay):
        existing_pp = env.get('PYTHONPATH', '')
        env['PYTHONPATH'] = overlay + (os.pathsep + existing_pp if existing_pp else '')

    subprocess.check_call(cmd, cwd=REPO_ROOT, env=env)

    dist_dir = os.path.join(nuitka_out, 'main.dist')
    if not os.path.isdir(dist_dir):
        raise RuntimeError('Expected Nuitka output directory not found: %s' % dist_dir)

    release_dir = os.path.join(out_dir, 'release')
    archive_stem = 'ToontownAnywhere-Client-%s-%s' % (args.version, plat)
    archive_path = _package_dist(dist_dir, release_dir, archive_stem, plat)
    manifest_path = write_manifest(
        archive_path,
        release_dir,
        plat=plat,
        version=args.version,
        url=args.url,
        sign_key_path=args.sign_key or None,
    )
    print('Packaged:', archive_path)
    print('Manifest:', manifest_path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
