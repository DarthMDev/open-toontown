"""Entry point for the native PC Open Toontown: Anywhere client."""

import argparse
import builtins
import json
import os
import ssl
import sys
import urllib.request

from .device import NativeDeviceSettings
from .hd_textures import apply_hd_textures, get_system_ram_mb
from .paths import get_bundle_dir, get_etc_dir, get_resources_dir, get_user_data_dir
from .wsproxy import LocalWSProxy, derive_ws_url


def _ensure_overlay_on_path():
    """Prepend docker/overlay when running from a source checkout without installed Astron direct."""
    try:
        import direct.distributed.AstronClientRepository  # noqa: F401
        return
    except ImportError:
        pass
    overlay = os.path.join(get_bundle_dir(), 'docker', 'overlay')
    if os.path.isdir(overlay) and overlay not in sys.path:
        sys.path.insert(0, overlay)


def _fetch_gameconfig(server_url, timeout=5.0):
    """Fetch <server>/gameconfig.json when available, returning a JSON string or None."""
    base = (server_url or '').strip().rstrip('/')
    if not base:
        return None
    if '://' not in base:
        base = 'https://' + base
    url = base + '/gameconfig.json'
    ctx = None
    if url.lower().startswith('https://'):
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={'User-Agent': 'ToontownAnywhere-Native/0.1'})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read().decode('utf-8')
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return json.dumps(parsed)
    except Exception as exc:
        print('native: could not fetch %s (%s); using defaults' % (url, exc), flush=True)
    return None


def _run_selftest(etc_dir, res_dir, data_dir, hd_plan=None):
    """Verify otpy installation, DC files, native modules, and loopback proxy without opening a window."""
    lines = []
    import panda3d.otp  # noqa: F401
    import panda3d.toontown  # noqa: F401
    lines.append('otpy: OK')

    from panda3d.core import Filename
    from panda3d.direct import DCFile
    dc = DCFile()
    for name in ('otp.dc', 'toon.dc'):
        dc_path = os.path.join(etc_dir, name)
        if not dc.read(Filename.fromOsSpecific(dc_path)):
            raise RuntimeError('Failed to read DC file: %s' % dc_path)
    lines.append('dc_hash: 0x%08x' % (dc.getHash() & 0xFFFFFFFF))

    import otp.settings.Settings  # noqa: F401
    import toontown.launcher.QuickLauncher  # noqa: F401
    import toontown.toonbase.GameConfig as GameConfig
    os.environ['OT_GAMECONFIG'] = '{"gag_xp_boost": 2}'
    GameConfig.resetCache()
    assert GameConfig.get('gag_xp_boost', 1) == 2
    lines.append('gameconfig: OK')

    import native.gamepad  # noqa: F401
    import native.keybinds  # noqa: F401
    device = builtins.ttaDevice
    assert len(device.rows()) >= 1
    lines.append('device_rows: %d' % len(device.rows()))

    with LocalWSProxy('ws://127.0.0.1:1/ws') as proxy:
        assert isinstance(proxy.bound_port, int) and proxy.bound_port > 0
        lines.append('wsproxy_port: %d' % proxy.bound_port)

    ram_mb = hd_plan.ram_mb if hd_plan is not None else get_system_ram_mb()
    lines.append('system_ram_mb: %s' % ('unknown' if ram_mb is None else ram_mb))
    if hd_plan is not None:
        lines.append('hd_textures: %s (%s)' % ('on' if hd_plan.enabled else 'off', hd_plan.reason))
    else:
        lines.append('hd_textures: off (not configured)')
    lines.append('etc_dir: %s' % etc_dir)
    lines.append('resources_dir: %s' % res_dir)
    lines.append('data_dir: %s' % data_dir)
    lines.append('SELFTEST OK')
    report = '\n'.join(lines) + '\n'
    print(report, end='', flush=True)

    out_path = os.environ.get('TTA_SELFTEST_OUT')
    if out_path:
        parent = os.path.dirname(os.path.abspath(out_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(report)
    return 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Open Toontown: Anywhere native desktop client')
    parser.add_argument('--server', default=os.environ.get('TTA_SERVER', ''), help='Server base URL (https://...)')
    parser.add_argument('--ws-url', default=os.environ.get('TTA_WS_URL', ''), help='Explicit WebSocket URL (wss://.../ws)')
    parser.add_argument('--token', default=os.environ.get('LOGIN_TOKEN', ''), help='Signed login token')
    parser.add_argument('--resources', default=os.environ.get('OT_RESOURCES_DIR', ''), help='Path to extracted resources/')
    parser.add_argument('--hd-pack', default=os.environ.get('OT_HD_PACK', ''), help='Path to optional hd_restoration.zip overlay')
    parser.add_argument('--data-dir', default=os.environ.get('OT_USER_DATA_DIR', ''), help='Writable user data directory')
    parser.add_argument('--gameconfig', default=os.environ.get('OT_GAMECONFIG', ''), help='gameconfig JSON string or file path')
    parser.add_argument('--selftest', action='store_true', help='Run headless native client self-test and exit')
    return parser.parse_args(argv)


def main(argv=None):
    os.environ['OT_NATIVE_CLIENT'] = '1'
    args = parse_args(argv)
    _ensure_overlay_on_path()

    try:
        data_dir = get_user_data_dir(args.data_dir or None)
    except OSError:
        if not args.selftest:
            raise
        import tempfile
        data_dir = os.path.join(tempfile.gettempdir(), 'ToontownAnywhere-selftest')
        os.makedirs(data_dir, exist_ok=True)
    os.environ['OT_USER_DATA_DIR'] = data_dir

    etc_dir = get_etc_dir()
    res_dir = get_resources_dir(args.resources or None)
    os.environ['OT_RESOURCES_DIR'] = res_dir

    if args.token:
        os.environ['LOGIN_TOKEN'] = args.token
    elif not os.environ.get('LOGIN_TOKEN'):
        os.environ['LOGIN_TOKEN'] = 'dev'

    if args.gameconfig:
        if os.path.isfile(args.gameconfig):
            with open(args.gameconfig, 'r', encoding='utf-8') as f:
                os.environ['OT_GAMECONFIG'] = f.read()
        else:
            os.environ['OT_GAMECONFIG'] = args.gameconfig
    elif args.server and not args.selftest:
        fetched = _fetch_gameconfig(args.server)
        if fetched:
            os.environ['OT_GAMECONFIG'] = fetched

    import otpy.install
    otpy.install.install()

    from panda3d.core import Filename, loadPrcFileData

    prc_path = os.path.join(etc_dir, 'Configrc.prc')
    if os.path.isfile(prc_path):
        with open(prc_path, 'r', encoding='utf-8') as f:
            prc_lines = [
                line for line in f
                if not line.lstrip().startswith(('dc-file ', 'model-path '))
            ]
        loadPrcFileData('Configrc.prc', ''.join(prc_lines))

    etc_parent = os.path.dirname(etc_dir)
    if os.path.isfile(os.path.join(etc_dir, 'twhitelist.dat')) and not args.selftest:
        try:
            os.chdir(etc_parent)
        except OSError:
            pass

    etc_panda = Filename.fromOsSpecific(etc_dir).getFullpath()
    res_panda = Filename.fromOsSpecific(res_dir).getFullpath()
    loadPrcFileData(
        'native-client-paths',
        '\n'.join([
            'window-title Toontown: Anywhere',
            'aspect-ratio 0',
            'model-path %s' % res_panda,
            'dc-file %s/toon.dc' % etc_panda,
            'dc-file %s/otp.dc' % etc_panda,
        ]),
    )

    device = NativeDeviceSettings(os.path.join(data_dir, 'device_settings.json'))
    device.apply_startup_prc()
    builtins.ttaDevice = device

    hd_plan = apply_hd_textures(
        res_dir=res_dir,
        mode=device.get('texture_quality'),
        pack_override=args.hd_pack or None,
        user_data_dir=data_dir,
        bundle_dir=get_bundle_dir(),
    )
    print('native: hd_textures=%s (%s)' % ('on' if hd_plan.enabled else 'off', hd_plan.reason), flush=True)

    if args.selftest:
        return _run_selftest(etc_dir, res_dir, data_dir, hd_plan=hd_plan)

    ws_url = args.ws_url.strip() or derive_ws_url(args.server)
    proxy = None
    if ws_url:
        proxy = LocalWSProxy(ws_url)
        port = proxy.start()
        os.environ['GAME_SERVER'] = '127.0.0.1:%d' % port
        loadPrcFileData('native-ws-proxy', 'server-failover')

    try:
        from toontown.launcher.QuickLauncher import QuickLauncher
        launcher = QuickLauncher()
        launcher.notify.info('Reached end of native.main.')
    finally:
        if proxy is not None:
            proxy.stop()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
