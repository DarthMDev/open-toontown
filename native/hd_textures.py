"""Optional RAM-gated HD texture overlay mounting for the native desktop client."""

import ctypes
import os
import sys

from panda3d.core import (
    Filename,
    VirtualFileMountSystem,
    VirtualFileSystem,
    loadPrcFileData,
)

HD_PACK_FILENAME = 'hd_restoration.zip'
AUTO_FULL_RAM_MB = 8192
AUTO_MEDIUM_RAM_MB = 4096
MEDIUM_MAX_TEXTURE_DIM = 1024
TEXTURE_QUALITY_MODES = ('auto', 'hd', 'standard')

# Keep ZipArchive / mount objects alive for the lifetime of the process so GC
# never closes an archive backing a mounted VirtualFileMountZip.
_ACTIVE_MOUNTS = []


class HDTexturePlan:
    """Decision record describing whether and how the HD texture overlay is applied."""

    def __init__(
        self,
        enabled,
        mode,
        pack_path,
        ram_mb,
        compressed_textures=False,
        max_texture_dimension=None,
        reason='',
    ):
        self.enabled = bool(enabled)
        self.mode = mode
        self.pack_path = pack_path
        self.ram_mb = ram_mb
        self.compressed_textures = bool(compressed_textures)
        self.max_texture_dimension = max_texture_dimension
        self.reason = reason

    def __repr__(self):
        return (
            'HDTexturePlan(enabled=%r, mode=%r, pack_path=%r, ram_mb=%r, '
            'compressed_textures=%r, max_texture_dimension=%r, reason=%r)'
            % (
                self.enabled,
                self.mode,
                self.pack_path,
                self.ram_mb,
                self.compressed_textures,
                self.max_texture_dimension,
                self.reason,
            )
        )


def _normalize_mode(mode):
    val = str(mode or 'auto').strip().lower()
    if val not in TEXTURE_QUALITY_MODES:
        return 'auto'
    return val


def get_system_ram_mb():
    """Return total physical system RAM in MiB, or None if unavailable."""
    env_override = os.environ.get('OT_SYSTEM_RAM_MB', '').strip()
    if env_override:
        try:
            parsed = int(env_override)
            if parsed > 0:
                return parsed
        except ValueError:
            pass

    if sys.platform == 'win32':
        try:
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ('dwLength', ctypes.c_ulong),
                    ('dwMemoryLoad', ctypes.c_ulong),
                    ('ullTotalPhys', ctypes.c_ulonglong),
                    ('ullAvailPhys', ctypes.c_ulonglong),
                    ('ullTotalPageFile', ctypes.c_ulonglong),
                    ('ullAvailPageFile', ctypes.c_ulonglong),
                    ('ullTotalVirtual', ctypes.c_ulonglong),
                    ('ullAvailVirtual', ctypes.c_ulonglong),
                    ('ullAvailExtendedVirtual', ctypes.c_ulonglong),
                ]

            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return int(stat.ullTotalPhys // (1024 * 1024))
        except Exception:
            pass

    if sys.platform == 'darwin':
        try:
            libc = ctypes.CDLL('libc.dylib')
            mem_bytes = ctypes.c_uint64(0)
            size = ctypes.c_size_t(ctypes.sizeof(mem_bytes))
            if libc.sysctlbyname(b'hw.memsize', ctypes.byref(mem_bytes), ctypes.byref(size), None, 0) == 0:
                if mem_bytes.value > 0:
                    return int(mem_bytes.value // (1024 * 1024))
        except Exception:
            pass

    if os.path.isfile('/proc/meminfo'):
        try:
            with open('/proc/meminfo', 'r', encoding='utf-8') as f:
                for line in f:
                    if line.startswith('MemTotal:'):
                        parts = line.split()
                        if len(parts) >= 2:
                            kb = int(parts[1])
                            if kb > 0:
                                return int(kb // 1024)
        except Exception:
            pass

    try:
        page_size = os.sysconf('SC_PAGE_SIZE')
        phys_pages = os.sysconf('SC_PHYS_PAGES')
        if page_size > 0 and phys_pages > 0:
            return int((page_size * phys_pages) // (1024 * 1024))
    except Exception:
        pass

    return None


def find_hd_pack(res_dir, override=None, user_data_dir=None, bundle_dir=None):
    """Locate hd_restoration.zip (or an unpacked overlay directory)."""
    explicit = []
    if override:
        explicit.append(override)
    env_pack = os.environ.get('OT_HD_PACK', '').strip()
    if env_pack:
        explicit.append(env_pack)

    for candidate in explicit:
        expanded = os.path.abspath(os.path.expanduser(candidate))
        if os.path.isfile(expanded) or os.path.isdir(expanded):
            return expanded
        print('native: explicit HD pack not found: %s' % expanded, flush=True)

    candidates = []
    if res_dir:
        candidates.append(os.path.join(res_dir, HD_PACK_FILENAME))
    if bundle_dir:
        candidates.append(os.path.join(bundle_dir, HD_PACK_FILENAME))
        candidates.append(os.path.join(bundle_dir, 'resources', HD_PACK_FILENAME))
    if user_data_dir:
        candidates.append(os.path.join(user_data_dir, HD_PACK_FILENAME))
        candidates.append(os.path.join(user_data_dir, 'resources', HD_PACK_FILENAME))

    for candidate in candidates:
        if not candidate:
            continue
        expanded = os.path.abspath(os.path.expanduser(candidate))
        if os.path.isfile(expanded) or os.path.isdir(expanded):
            return expanded
    return None


def resolve_hd_policy(mode, ram_mb, pack_path):
    """Determine HD texture overlay settings for the given mode, RAM, and pack path."""
    norm = _normalize_mode(mode)
    if norm == 'standard':
        return HDTexturePlan(
            enabled=False,
            mode=norm,
            pack_path=pack_path,
            ram_mb=ram_mb,
            reason='disabled by user (standard)',
        )
    if not pack_path:
        return HDTexturePlan(
            enabled=False,
            mode=norm,
            pack_path=None,
            ram_mb=ram_mb,
            reason='no %s found' % HD_PACK_FILENAME,
        )
    if norm == 'hd':
        return HDTexturePlan(
            enabled=True,
            mode=norm,
            pack_path=pack_path,
            ram_mb=ram_mb,
            compressed_textures=True,
            max_texture_dimension=None,
            reason='enabled by user (full HD)',
        )
    if ram_mb is None:
        return HDTexturePlan(
            enabled=False,
            mode=norm,
            pack_path=pack_path,
            ram_mb=None,
            reason='system RAM unknown (auto)',
        )
    if ram_mb >= AUTO_FULL_RAM_MB:
        return HDTexturePlan(
            enabled=True,
            mode=norm,
            pack_path=pack_path,
            ram_mb=ram_mb,
            compressed_textures=True,
            max_texture_dimension=None,
            reason='auto full HD (%d MB RAM)' % ram_mb,
        )
    if ram_mb >= AUTO_MEDIUM_RAM_MB:
        return HDTexturePlan(
            enabled=True,
            mode=norm,
            pack_path=pack_path,
            ram_mb=ram_mb,
            compressed_textures=True,
            max_texture_dimension=MEDIUM_MAX_TEXTURE_DIM,
            reason='auto HD capped at %d px (%d MB RAM)' % (MEDIUM_MAX_TEXTURE_DIM, ram_mb),
        )
    return HDTexturePlan(
        enabled=False,
        mode=norm,
        pack_path=pack_path,
        ram_mb=ram_mb,
        reason='low RAM (%d MB < %d MB)' % (ram_mb, AUTO_MEDIUM_RAM_MB),
    )


def unmount_hd_textures():
    """Unmount any HD texture overlays mounted by apply_hd_textures()."""
    if not _ACTIVE_MOUNTS:
        return
    vfs = VirtualFileSystem.getGlobalPtr()
    while _ACTIVE_MOUNTS:
        _archive, mount = _ACTIVE_MOUNTS.pop()
        try:
            vfs.unmount(mount)
        except Exception:
            pass


def apply_hd_textures(
    res_dir,
    mode='auto',
    pack_override=None,
    user_data_dir=None,
    bundle_dir=None,
    ram_mb=None,
):
    """Evaluate RAM policy and, when enabled, mount the HD texture overlay on res_dir."""
    detected_ram = get_system_ram_mb() if ram_mb is None else ram_mb
    pack_path = find_hd_pack(
        res_dir,
        override=pack_override,
        user_data_dir=user_data_dir,
        bundle_dir=bundle_dir,
    )
    plan = resolve_hd_policy(mode, detected_ram, pack_path)
    if not plan.enabled:
        return plan

    try:
        res_fn = Filename.fromOsSpecific(os.path.abspath(res_dir))
        vfs = VirtualFileSystem.getGlobalPtr()
        if os.path.isdir(plan.pack_path):
            mount = VirtualFileMountSystem(Filename.fromOsSpecific(plan.pack_path))
            ok = vfs.mount(mount, res_fn, VirtualFileSystem.MFReadOnly)
            if not ok:
                plan.enabled = False
                plan.reason = 'failed to mount HD directory'
                return plan
            _ACTIVE_MOUNTS.append((None, mount))
        else:
            from panda3d.core import VirtualFileMountZip, ZipArchive
            za = ZipArchive()
            if not za.openRead(Filename.fromOsSpecific(plan.pack_path)):
                plan.enabled = False
                plan.reason = 'failed to open HD pack'
                return plan
            if za.getNumSubfiles() <= 0 or not za.readSubfile(0):
                plan.enabled = False
                plan.reason = 'HD pack is empty or unreadable'
                return plan
            mount = VirtualFileMountZip(za)
            ok = vfs.mount(mount, res_fn, VirtualFileSystem.MFReadOnly)
            if not ok:
                plan.enabled = False
                plan.reason = 'failed to mount HD pack'
                return plan
            _ACTIVE_MOUNTS.append((za, mount))
    except Exception as exc:
        print('native: could not mount HD texture pack %s (%s)' % (plan.pack_path, exc), flush=True)
        plan.enabled = False
        plan.reason = 'mount error: %s' % exc
        return plan

    # These PRC vars are global to Panda3D (not scoped per texture). They are only
    # set when the HD overlay is active:
    # - compressed-textures 1 lets the GPU driver use S3TC/BC1-BC3 (4x-6x less VRAM)
    #   for the much larger restoration sheets.
    # - keep-texture-ram 0 drops the CPU-side copy after upload to avoid doubling RAM;
    #   no game code calls getRamImage().
    prc_lines = []
    if plan.compressed_textures:
        prc_lines.append('compressed-textures 1')
    prc_lines.append('keep-texture-ram 0')
    if plan.max_texture_dimension is not None:
        prc_lines.append('max-texture-dimension %d' % int(plan.max_texture_dimension))
    loadPrcFileData('native-hd-textures', '\n'.join(prc_lines))
    return plan
