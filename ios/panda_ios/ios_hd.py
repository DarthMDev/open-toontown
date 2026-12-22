"""Download, stage and mount the optional restoration textures on the iOS engine."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import urllib.request
import zipfile

from hd_textures import apply_hd_textures, resolve_hd_policy, unmount_hd_textures

PACK_URL = 'https://github.com/lPuffyy/toontown-anywhere-resources/releases/download/hd-restoration-v1/hd_restoration.zip'
PACK_SHA256 = '473d32f5c3975b351fd13b7adbf20637565d3bcb7ae59b4daecef33eee26669b'
PACK_SIZE = 176857978
MAX_UNPACKED_SIZE = 256 * 1024 * 1024
FULL_HD_BUDGET_MB = 3072
_memory = dict(physical=None, available=None)
_prepared = None
_status = 'Textures have not loaded yet.'


def set_memory(physical, available):
    for key, value in (('physical', physical), ('available', available)):
        try:
            value = int(value)
            _memory[key] = value if value > 0 else None
        except (TypeError, ValueError):
            _memory[key] = None


def policy(mode, pack_path='pending'):
    plan = resolve_hd_policy(mode, _memory['physical'], str(pack_path))
    # Total device RAM is not the app's usable memory budget. Leave room for
    # models, audio and transient decode buffers; explicit HD remains selectable.
    if plan.enabled:
        plan.compressed_textures = False  # GLES1 on iOS cannot use desktop S3TC.
        plan.max_texture_dimension = plan.max_texture_dimension or 2048
        if plan.mode == 'auto' and (_memory['available'] is None or _memory['available'] < FULL_HD_BUDGET_MB):
            plan.max_texture_dimension = 1024
            plan.reason = 'Auto HD, 1024 px (iOS app memory budget)'
    return plan


def _installed(root):
    try:
        data = json.loads((root / '.installed.json').read_text())
        return data['sha256'] == PACK_SHA256 and data['files'] and all((root / p).is_file() for p in data['files'])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _extract(archive, staging, progress):
    with zipfile.ZipFile(archive) as z:
        files = [i for i in z.infolist() if not i.is_dir()]
        if not files or sum(i.file_size for i in files) > MAX_UNPACKED_SIZE:
            raise ValueError('HD texture archive has an invalid size')
        names = []
        for i, entry in enumerate(files):
            name = PurePosixPath(entry.filename)
            # This is a texture-only overlay; never install code, config or links.
            if (name.is_absolute() or '..' in name.parts or '\\' in entry.filename
                    or len(name.parts) != 3 or not name.parts[0].startswith('phase_')
                    or name.parts[1] != 'maps' or name.suffix.lower() not in ('.jpg', '.rgb')
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Unexpected HD texture path: ' + entry.filename)
            target = staging.joinpath(*name.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, target.open('wb') as dest:
                shutil.copyfileobj(src, dest, 256 * 1024)
            names.append(entry.filename)
            progress(.85 + .15 * (i + 1) / len(files), 'Installing HD textures…')
        (staging / '.installed.json').write_text(json.dumps(dict(sha256=PACK_SHA256, files=names)))


def prepare(data_dir, mode, progress=lambda fraction, text: None):
    """Runs on the download worker, without touching the renderer or the VFS."""
    global _prepared, _status
    _prepared = None
    plan = policy(mode)
    if not plan.enabled:
        _status = 'Standard textures: ' + plan.reason
        return ''
    root = Path(data_dir) / 'hd-textures'
    if _installed(root):
        _prepared = root
        _status = 'HD textures ready (%d px); applied at game start.' % plan.max_texture_dimension
        return ''
    part = Path(data_dir) / 'hd_restoration.zip.part'
    staging = Path(data_dir) / 'hd-textures.staging'
    try:
        root.parent.mkdir(parents=True, exist_ok=True)
        # Download plus extracted files plus margin; do not begin a partial install
        # that cannot fit. An existing valid overlay stays untouched on failure.
        if shutil.disk_usage(root.parent).free < PACK_SIZE + MAX_UNPACKED_SIZE + 64 * 1024 * 1024:
            raise OSError('Not enough free space for the HD texture download and installation')
        progress(0, 'Downloading HD textures…')
        digest = hashlib.sha256()
        got = 0
        req = urllib.request.Request(PACK_URL, headers={'User-Agent': 'TTAnywhere-iOS'})
        with urllib.request.urlopen(req, timeout=60) as response, part.open('wb') as dest:
            while True:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                got += len(chunk)
                if got > PACK_SIZE:
                    raise ValueError('HD texture download exceeds the expected size')
                digest.update(chunk)
                dest.write(chunk)
                progress(.85 * got / PACK_SIZE, 'Downloading HD textures… (%d / %d MB)' % (got // 1048576, PACK_SIZE // 1048576))
        if got != PACK_SIZE or digest.hexdigest() != PACK_SHA256:
            raise ValueError('HD texture download failed checksum verification')
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir()
        _extract(part, staging, progress)
        shutil.rmtree(root, ignore_errors=True)
        staging.replace(root)
        _prepared = root
        _status = 'HD textures ready (%d px); applied at game start.' % plan.max_texture_dimension
        return ''
    except Exception as exc:
        _status = 'Standard textures: HD unavailable (%s)' % exc
        print('ios_hd:', _status, flush=True)
        return str(exc)
    finally:
        part.unlink(missing_ok=True)
        shutil.rmtree(staging, ignore_errors=True)


def mount(data_dir, resource_dir, mode):
    """Mount only after Configrc and before ShowBase loads any game assets."""
    global _status
    from panda3d.core import loadPrcFileData
    unmount_hd_textures()
    wanted = policy(mode)
    root = Path(data_dir) / 'hd-textures'
    ready = _prepared == root or _installed(root)
    plan = apply_hd_textures(resource_dir, mode=mode if wanted.enabled and ready else 'standard',
                             pack_override=str(root) if ready else None,
                             ram_mb=_memory['physical'])
    if plan.enabled:
        plan.max_texture_dimension = wanted.max_texture_dimension
        _status = 'HD textures active (%d px, %s).' % (wanted.max_texture_dimension, 'HD' if mode == 'hd' else mode.title())
    elif wanted.enabled:
        _status = 'Standard textures: HD pack unavailable.'
    else:
        _status = 'Standard textures: ' + wanted.reason
    # Never request desktop GPU compression from the iOS GLES1 backend.
    loadPrcFileData('ios-textures', 'compressed-textures 0\nkeep-texture-ram 0\nmax-texture-dimension %d' % (wanted.max_texture_dimension if plan.enabled else 0))
    plan.compressed_textures = False
    plan.reason = _status
    print('ios_hd:', _status, 'device MB:', _memory, flush=True)
    return plan


def status():
    return _status
