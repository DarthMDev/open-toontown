"""Prevent assembly with a cached engine that predates required iOS display fixes."""
import hashlib
from pathlib import Path
import sys


def fingerprint():
    root = Path(__file__).parent
    digest = hashlib.sha256()
    for name in ('build_ios.sh', 'fetch_sources.py', 'patch_sources.py', 'patch_layout.py', 'replay.py'):
        digest.update(name.encode())
        digest.update((root / name).read_bytes())
    return digest.hexdigest()


if __name__ == '__main__':
    mode, target = sys.argv[1:]
    stamp = Path(target) / 'engine-inputs.sha256'
    if mode == 'write':
        stamp.write_text(fingerprint() + '\n')
    elif not stamp.is_file() or stamp.read_text().strip() != fingerprint():
        raise SystemExit('Native engine stage is stale; rebuild the Native iOS engine stage workflow.')
