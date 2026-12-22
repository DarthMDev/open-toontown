"""Launcher for the Toontown: Anywhere client on iOS (the TTA flavour of ios_game.py; the app build copies this file over ios_game.py when
FLAVOR=tta). The UIKit shell (main.m) calls the same functions as before; they now do the Toontown: Anywhere things:

  start_download(docs, server)   - background: check /packs.json and download what changed (same packs the browser and Windows apps use)
  ui_status()                    - 'fraction|message|detail|done|error' for the progress screen
  check_login(server, user, password, saved_token) - JSON sign-in/refresh result with the server's session token
  recovery_call(_hex)            - /setrecovery and /recover
  test_server(_hex)              - "Change server": checks that the address serves Toontown: Anywhere's game files
  set_screen(w, h, l, r, t, b)   - the screen's size and safe area in pixels (UIKit's safeAreaInsets); called again whenever they change
  launch(...)                    - start the game (the game's own ToontownStart, with otpy and the WebSocket connection)
  step()                         - one main-loop iteration (from a CADisplayLink)
  ui_*                           - the touch controls and typed chat, the same game-control code the browser and the Windows app use

Everything that is not iOS-specific is the shared tta_native package (copied in next to this file by sync_tta.py).
"""
import json
import os
import sys
import threading
import time
import traceback
import ssl

_HERE = os.path.dirname(os.path.abspath(__file__))
_CA = os.path.join(_HERE, "cacert.pem")
if os.path.exists(_CA):
    ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=_CA)        # iOS has no system CA store for Python
for _p in (_HERE, os.path.join(_HERE, "vendor")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

import urllib.request
_op = urllib.request.build_opener()
_op.addheaders = [("User-Agent", "TTAnywhere-iOS/0.1")]          # Cloudflare rejects Python's own user agent
urllib.request.install_opener(_op)

from tta_native import auth as _auth                                   # noqa: E402
from tta_native import controls as _controls                           # noqa: E402
from tta_native.packs import Updater as _Updater                       # noqa: E402

RESOURCE_SERVER_HINT = [None]
_opts = {}                      # options chosen in the settings cog (main.m sends them): 'fps', 'smooth_edges' (same names as the spec's row ids)
_updater = [None]
_screen = {"w": 0.0, "h": 0.0, "l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0}
_frames = [0]
_step_err = [0]
_device = None
_active = True
_reconnect = {'since': 0, 'tries': []}


def set_active(value):
    global _active
    _active = value == '1'
    return 'ok'


_tasks_down = False


def set_tasks(value):
    global _tasks_down
    down = value == '1'
    if down != _tasks_down:
        from direct.showbase.MessengerGlobal import messenger
        messenger.send('end' if down else 'end-up')
        _tasks_down = down
    return 'ok'


def _auto_reconnect(b):
    """Match the browser's bounded foreground reconnect after iOS suspends networking."""
    if not _active:
        return
    cr = getattr(b, 'cr', None)
    fsm = getattr(cr, 'loginFSM', None)
    state = fsm.getCurrentState() if fsm else None
    if state is None or state.getName() != 'noConnection':
        _reconnect['since'] = 0
        return
    if getattr(cr, 'bootedIndex', None) in (100, 127, 152):
        return
    now = time.time()
    if not _reconnect['since']:
        _reconnect['since'] = now
        return
    if now - _reconnect['since'] < 1.5:
        return
    _reconnect['tries'] = [t for t in _reconnect['tries'] if now - t < 180]
    if len(_reconnect['tries']) >= 3:
        return
    _reconnect['tries'].append(now)
    _reconnect['since'] = 0
    box = getattr(cr, 'lostConnectionBox', None)
    if box is not None:
        box.doneStatus = 'ok'
    from direct.showbase.MessengerGlobal import messenger
    messenger.send('lostConnectionAck')

# the touch controls and typed chat: the shell calls these by name (see main.m)
for _n in dir(_controls):
    if _n.startswith("ui_"):
        globals()[_n] = getattr(_controls, _n)


_analog_walker = [False]


def ui_analog(ax, ay):
    """The thumb stick's real position (-1..1; right and forward are positive): the walker (see _install_analog_walker) then walks and turns
    as fast as the stick is pushed. The on/off flags from ui_move still go too (minigames read the keys)."""
    _controls.ui_analog(ax, ay)


def _install_analog_walker():
    """Make the game's walker follow the stick's position. It has to be in place before the avatar's controls are switched on (the walker's task
    keeps the function it had then), so launch() calls this right after the engine's base class is imported. If anything about it fails the
    stick just goes on working as on/off, as before."""
    try:
        from direct.controls import GravityWalker as _gw
        walker = _gw.GravityWalker
        input_state = _gw.inputState
        orig = walker.handleAvatarControls

        def handle(self, task):
            ax, ay = _controls._analog
            if not ax and not ay:
                return orig(self, task)
            held = {"forward": ay > 0, "reverse": ay < 0, "turnLeft": ax < 0, "turnRight": ax > 0}
            fs, rs, ts = self.avatarControlForwardSpeed, self.avatarControlReverseSpeed, self.avatarControlRotateSpeed
            self.avatarControlForwardSpeed = fs * min(1.0, abs(ay))
            self.avatarControlReverseSpeed = rs * min(1.0, abs(ay))
            self.avatarControlRotateSpeed = ts * min(1.0, abs(ax))
            real = input_state.isSet
            input_state.isSet = lambda name: held[name] if name in held else real(name)
            try:
                return orig(self, task)
            finally:
                del input_state.isSet
                self.avatarControlForwardSpeed, self.avatarControlReverseSpeed, self.avatarControlRotateSpeed = fs, rs, ts

        walker.handleAvatarControls = handle
        _analog_walker[0] = True
        print("ios_game: analog stick walker installed", flush=True)
    except BaseException:
        print("ios_game: analog stick walker not installed", traceback.format_exc(), flush=True)


# ---- files
def start_download(docs, server):
    RESOURCE_SERVER_HINT[0] = server
    u = _Updater(server, docs, log=lambda m: print("ios_game:", m, flush=True))
    _updater[0] = u
    u.start()
    return "ok"


_texture_state = dict(fraction=0, text='', finished=False, error='')


def set_memory(physical, available):
    import ios_hd
    ios_hd.set_memory(physical, available)
    return 'ok'


def start_texture_download(docs):
    import ios_hd
    mode = _opts.get('texture_quality', 'auto')
    _texture_state.update(fraction=0, text='Preparing textures…', finished=False, error='')

    def work():
        try:
            def progress(fraction, text):
                _texture_state.update(fraction=fraction, text=text)
            error = ios_hd.prepare(docs, mode, progress)
            _texture_state.update(error=error, text=ios_hd.status(), fraction=1)
        except Exception as exc:
            _texture_state.update(error=str(exc), text='Continuing with Standard textures.')
        finally:
            _texture_state['finished'] = True
    threading.Thread(target=work, daemon=True).start()
    return 'ok'


def texture_download_status():
    return json.dumps(_texture_state)


def texture_status_text():
    import ios_hd
    return ios_hd.status()


def ui_status():
    u = _updater[0]
    if u is None:
        return "0.0000|starting||0|"
    st = u.state
    total = st.get("total_bytes", 0)
    frac = min(1.0, st.get("done_bytes", 0) / total) if total else (1.0 if st.get("finished") and not st.get("error") else 0.0)
    detail = ("%d MB of %d MB" % (st["done_bytes"] // 1048576, total // 1048576)) if total else ""
    return "%.4f|%s|%s|%d|%s" % (frac, str(st.get("text", "")).replace("|", "/"), detail, 1 if (st.get("finished") and not st.get("error")) else 0,
                                 str(st.get("error", "")).replace(chr(10), " | "))


def status():
    u = _updater[0]
    if u is None:
        return "starting", False, None
    st = u.state
    return st.get("text", ""), bool(st.get("finished")) and not st.get("error"), st.get("error") or None


# ---- sign-in and recovery
def check_login(server, user, password="", saved_token=""):
    return json.dumps(_auth.authenticate(server, user, password, saved_token))


def recovery_call(server, path, text):
    from tta_native.auth import _post
    status, msg = _post(server, path, text)
    return "ok" if status == 200 else (msg or "That didn't work.")


def recovery_call_hex(server, path, hextext):
    return recovery_call(server, path, bytes.fromhex(hextext).decode("utf-8"))


def test_server(res, game):
    """'ok|<file server>|<game server>' or a message. The game server field is not used (the game connects through the file server's
    /ws address), so it is passed through unchanged."""
    res = res.strip().rstrip("/")
    cands = [res] if "://" in res else ["https://" + res, "http://" + res]
    if "://" in res and not res.lower().startswith(("http://", "https://")):
        return "The server address should start with http:// or https://"
    last = "Can't reach the server."
    for u in cands:
        try:
            with urllib.request.urlopen(u + "/packs.json", timeout=12) as r:
                head = r.read(64).lstrip()
            if head[:1] == b"[":
                return "ok|%s|%s" % (u, game.strip() or u)
            last = "That address doesn't look like a Toontown: Anywhere server (no game file list found)."
        except Exception:
            last = "Can't reach the server. Check the address and your connection."
    return last


def test_server_hex(res_hex, game_hex):
    return test_server(bytes.fromhex(res_hex).decode("utf-8"), bytes.fromhex(game_hex).decode("utf-8"))


# ---- screen shape and safe area
def set_screen(w, h, left, right, top, bottom):
    """Pixels. Called before the game starts and again whenever the screen's size or safe area changes (a rotation, a foldable opening or
    closing, Stage Manager resizing the window, a bar showing or hiding)."""
    new = {"w": float(w), "h": float(h), "l": float(left), "r": float(right), "t": float(top), "b": float(bottom)}
    changed = new != _screen
    _screen.update(new)
    if changed:
        try:
            from tta_native import display
            display.refresh()
        except BaseException:
            pass
        _resize_game_window()


def _screen_insets():
    return _screen["l"], _screen["r"], _screen["t"], _screen["b"]


def _fit_frame_rate_meter(b):
    meter = getattr(b, 'frameRateMeter', None)
    if meter is None:
        return
    region = meter.getDisplayRegion()
    if region is None:
        return
    w, h = max(1, b.win.getXSize()), max(1, b.win.getYSize())
    padding = h * 0.025
    left, right, top, bottom = _screen_insets()
    region.setDimensions(min(0.45, (left + padding) / w), max(0.55, 1 - (right + padding) / w),
                         min(0.45, (bottom + padding) / h), max(0.55, 1 - (top + padding) / h))


def _resize_game_window():
    """Ask the game's window to match the screen's new size (the window object follows the UIKit view on iOS; this makes sure Panda's
    own idea of the size, which sets the 3D view's shape and the screen-edge anchors, is updated)."""
    import builtins
    b = getattr(builtins, "base", None)
    if b is None or getattr(b, "win", None) is None or _screen["w"] <= 0:
        return
    try:
        from panda3d.core import WindowProperties
        cur = b.win.getProperties()
        if (cur.getXSize(), cur.getYSize()) != (int(_screen["w"]), int(_screen["h"])):
            props = WindowProperties()
            props.setSize(int(_screen["w"]), int(_screen["h"]))
            b.win.requestProperties(props)
            print("ios_game: window resize requested to %dx%d (was %dx%d)" % (_screen["w"], _screen["h"], cur.getXSize(), cur.getYSize()), flush=True)
        aspect = float(max(1, cur.getXSize())) / max(1, cur.getYSize())
        b.camLens.setAspectRatio(aspect)
        b.adjustWindowAspectRatio(aspect)
        _fit_frame_rate_meter(b)
    except BaseException:
        print("ios_game: window resize failed", traceback.format_exc(), flush=True)


# ---- options from the settings cog
def set_option(name, value):
    """'fps': show or hide the frame counter now. 'smooth_edges': used the next time the game starts."""
    _opts[name] = str(value)
    if _device is not None:
        _device.set_native(name, value)
    if name == "fps":
        import builtins
        b = getattr(builtins, "base", None)
        if b is not None:
            try:
                b.setFrameRateMeter(str(value) != "0")
            except BaseException:
                print("ios_game: frame counter failed", traceback.format_exc(), flush=True)
    return 'ok'


# ---- the game
def _openal_problem():
    """None when the phone's OpenAL can make a source (what every sound needs), otherwise a short reason. Done before the game starts so a phone whose
    sound does not work gets the game without sound instead of a crash in the sound code."""
    try:
        import ctypes
        al = ctypes.CDLL("/System/Library/Frameworks/OpenAL.framework/OpenAL")
    except BaseException:
        return None                                   # cannot check: leave the sound on
    try:
        al.alcOpenDevice.restype = ctypes.c_void_p
        al.alcOpenDevice.argtypes = [ctypes.c_char_p]
        al.alcCreateContext.restype = ctypes.c_void_p
        al.alcCreateContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        al.alcMakeContextCurrent.argtypes = [ctypes.c_void_p]
        al.alcDestroyContext.argtypes = [ctypes.c_void_p]
        al.alcCloseDevice.argtypes = [ctypes.c_void_p]
        al.alGenSources.argtypes = [ctypes.c_int, ctypes.c_void_p]
        al.alDeleteSources.argtypes = [ctypes.c_int, ctypes.c_void_p]
        al.alGetError.restype = ctypes.c_int
        dev = al.alcOpenDevice(None)
        if not dev:
            return "no audio device"
        ctx = al.alcCreateContext(dev, None)
        if not ctx:
            al.alcCloseDevice(dev)
            return "no audio context"
        al.alcMakeContextCurrent(ctx)
        src = (ctypes.c_uint * 8)()
        al.alGetError()
        al.alGenSources(8, ctypes.byref(src))
        err = al.alGetError()
        if err == 0:
            al.alDeleteSources(8, ctypes.byref(src))
        al.alcMakeContextCurrent(None)
        al.alcDestroyContext(ctx)
        al.alcCloseDevice(dev)
        return None if err == 0 and src[0] else "alGenSources error %d" % err
    except BaseException:
        print("ios_game: sound check failed", traceback.format_exc(), flush=True)
        return None


def launch(docs, frameworks, game_server, token, app_dir):
    global _device
    import builtins
    from device import IOSDeviceSettings
    _device = IOSDeviceSettings(os.path.join(docs, 'device_settings.json'), _opts)
    builtins.ttaDevice = _device
    from panda3d.core import ExecutionEnvironment, Filename, VirtualFileSystem, loadPrcFile, loadPrcFileData
    server = (RESOURCE_SERVER_HINT[0] or "").rstrip("/")
    if not server:
        raise RuntimeError("no server address")
    if not _auth.token_user(token):
        raise RuntimeError("Sign in again before starting the game.")
    os.environ["LOGIN_TOKEN"] = token
    os.environ["OT_USER_DATA_DIR"] = docs
    os.environ["OT_NATIVE_CLIENT"] = "1"
    try:
        req = urllib.request.Request(server + "/gameconfig.json", headers={"User-Agent": "TTAnywhere-iOS"})
        with urllib.request.urlopen(req, timeout=5) as response:
            config = json.load(response)
        if isinstance(config, dict):
            os.environ["OT_GAMECONFIG"] = json.dumps(config)
    except Exception:
        print("ios_game: using default game configuration", flush=True)
    from ios_bootstrap import check_physics
    check_physics()
    game_dir = os.path.join(docs, "game")
    os.chdir(game_dir)
    VirtualFileSystem.get_global_ptr().chdir(Filename.from_os_specific(game_dir))        # Panda caches the folder it started in
    ExecutionEnvironment.set_environment_variable("MAIN_DIR", Filename.from_os_specific(game_dir).get_fullpath())
    sys.path.insert(0, game_dir)
    os.makedirs(os.path.join(docs, "logs"), exist_ok=True)
    print("ios_game.launch: cwd =", os.getcwd(), "server", server, flush=True)

    from tta_native import display, hud, netlayer
    from urllib.parse import urlsplit, urlunsplit
    endpoint = urlsplit(server)
    netlayer.WS_URL = urlunsplit(("wss" if endpoint.scheme == "https" else "ws", endpoint.netloc,
                                endpoint.path.rstrip("/") + "/ws", "", ""))
    netlayer.CA_FILE = _CA if os.path.exists(_CA) else None
    display.set_provider(_screen_insets)

    # the game's own options file picks the window size: full screen at this screen's size, so the game fills the whole screen
    try:
        opts = {}
        p = os.path.join(docs, "useropt.json")
        if os.path.exists(p):
            try:
                opts = json.load(open(p, encoding="utf8"))
            except (OSError, ValueError):
                opts = {}
        opts["windowed-mode"] = False
        if _screen["w"] > 0:
            opts["resolution"] = [int(_screen["w"]), int(_screen["h"])]
        json.dump(opts, open(p, "w", encoding="utf8"), indent=4)
    except OSError:
        pass

    loadPrcFile(Filename("etc/Configrc.prc"))
    audio = "p3openal_audio" if os.path.exists(os.path.join(frameworks, "libp3openal_audio.dylib")) else "null"
    if audio != "null":
        problem = _openal_problem()
        print("ios_game.launch: sound check:", problem or "ok", flush=True)
        if problem:
            audio = "null"
    if audio != "null" and (os.environ.get("TTA_NOAUDIO") == "1" or os.path.exists(os.path.join(docs, "tta_noaudio"))):
        audio = "null"
        print("ios_game.launch: sound is off on this phone (the last run crashed in the sound code)", flush=True)
    for line in ("plugin-path " + frameworks, "load-display pandagles", "audio-library-name " + audio, "toontown-auto-run 0", "want-dev #f",
                 "connect-method native", "notify-level warning", "dna-path resources", "default-model-extension .bam", "interpolate-frames 1",
                 "aspect-ratio 0", "sync-video 1", "garbage-collect-states-rate 0.05", "dna-ram-cache-hood-models #f"):    # (no model cache: memory is what iOS kills for)
        loadPrcFileData("", line)
    import ios_hd
    hd_plan = ios_hd.mount(docs, os.path.join(game_dir, 'resources'), _device.get('texture_quality'))
    _device.texture_status = hd_plan.reason
    smooth = _opts.get("smooth_edges", "1") != "0"                         # the cog's "Smooth edges"
    loadPrcFileData("", "framebuffer-multisample %d" % (1 if smooth else 0))
    loadPrcFileData("", "multisamples %d" % (4 if smooth else 0))
    try:
        from direct.showbase import ShowBaseGlobal
        import builtins
        ShowBaseGlobal.__dev__ = False
        builtins.__dev__ = False
    except BaseException:
        pass
    from direct.showbase.ShowBase import ShowBase
    _install_analog_walker()
    hud.install(ShowBase, lambda: tuple(list(_screen_insets()) + [max(1.0, _screen["h"])]))
    # No startup splash in this app (the Disney logo, the version text and the loading bar are not wanted): everything the game draws in 2D
    # while it starts is hidden until launch() has finished and the loading screen is off for that time.
    try:
        from toontown.toontowngui import ToontownLoadingScreen as _tls
        _cls = _tls.ToontownLoadingScreen
        _saved = {n: getattr(_cls, n) for n in ("begin", "tick", "abort", "end")}
        _cls.begin = lambda self, range, label, gui, tipCategory: None
        _cls.tick = lambda self: None
        _cls.abort = lambda self: None
        _cls.end = lambda self: (0, 0)
        _loading_saved.update(cls=_cls, methods=_saved)
    except BaseException:
        print("ios_game: could not turn the loading screen off", traceback.format_exc(), flush=True)
    _orig_open = ShowBase.openMainWindow

    def _open_main_window(self, *args, **kwargs):
        # EAGL's buffer is undefined after presenting: clear all of it every frame from the very first one (the loading screen is drawn
        # before the shell's main loop starts, and without this it flickers)
        res = _orig_open(self, *args, **kwargs)
        try:
            from panda3d.core import Vec4
            w = self.win
            w.set_clear_color_active(True)
            w.set_clear_color(Vec4(0, 0, 0, 1))
            w.set_clear_depth_active(True)
            w.set_clear_stencil_active(True)
            self.aspect2d.hide()                  # (shown again when launch() has finished)
        except BaseException:
            print("ios_game: early clear failed", traceback.format_exc(), flush=True)
        return res
    ShowBase.openMainWindow = _open_main_window
    netlayer.install()
    import otpy.install
    otpy.install.install()

    import builtins
    from toontown.launcher.ToontownDummyLauncher import ToontownDummyLauncher

    class IOSLauncher(ToontownDummyLauncher):
        def getPlayToken(self):
            return token

    class _Game:
        name = "toontown"
        process = "client"
    builtins.launcher = IOSLauncher()
    builtins.game = _Game()

    sys.argv = ["ToontownStart"]
    import runpy
    try:
        runpy.run_module("toontown.toonbase.ToontownStart", run_name="__main__")
        print("ios_game.launch: ToontownStart returned; base =", getattr(builtins, "base", None), flush=True)
    except SystemExit as e:
        print("ios_game.launch: SystemExit", e.code, flush=True)
        raise
    except BaseException:
        print("ios_game.launch: EXCEPTION", traceback.format_exc(), flush=True)
        raise
    _end_startup()
    _install_extras()      # (the shell steps the main loop itself, so the helpers are set up here, once the window exists)


def launch_status(docs, frameworks, game_server, token, app_dir):
    try:
        launch(docs, frameworks, game_server, token, app_dir)
        return "LAUNCH OK"
    except BaseException:
        return "LAUNCH FAIL " + "\n".join(traceback.format_exc().strip().splitlines()[-8:])


def device_requests():
    return _device.requests() if _device is not None else '[]'


def news_json(data_dir):
    from website_news import load
    return json.dumps(load(data_dir))


_loading_saved = {}


_backdrop = []


def _make_backdrop(base_obj, docs_dir, frameworks_dir):
    """While the game starts, draw the start screen's cloud picture across the whole window so the frames the game presents look the same as
    the start screen behind them (black frames flickering over it did not)."""
    try:
        from panda3d.core import CardMaker, Filename, TextureStage, TexturePool
        path = None
        for cand in (os.path.join(docs_dir, "ui", "background.jpg"), os.path.join(os.path.dirname(frameworks_dir), "ui_bundled", "background.jpg")):
            if os.path.exists(cand):
                path = cand
                break
        if path is None:
            return
        tex = TexturePool.load_texture(Filename.from_os_specific(path))
        if tex is None:
            return
        win = base_obj.win
        asp = float(win.get_x_size()) / max(1.0, float(win.get_y_size()))
        img = float(tex.get_x_size()) / max(1.0, float(tex.get_y_size()))
        su, sv = (1.0, img / asp) if asp > img else (asp / img, 1.0)           # fill the window, cropping what does not fit
        cm = CardMaker("tta-backdrop")
        cm.set_frame(-1, 1, -1, 1)
        card = base_obj.render2d.attach_new_node(cm.generate())
        card.set_texture(tex)
        ts = TextureStage.get_default()
        card.set_tex_scale(ts, su, sv)
        card.set_tex_offset(ts, (1.0 - su) / 2.0, (1.0 - sv) / 2.0)
        card.set_bin("background", 0)
        card.set_depth_test(False)
        card.set_depth_write(False)
        _backdrop.append(card)
    except BaseException:
        print("ios_game: startup backdrop failed", traceback.format_exc(), flush=True)


_first_block = {"seen": False, "active": False}


def _drop_backdrop():
    try:
        while _backdrop:
            _backdrop.pop().remove_node()
    except BaseException:
        print("ios_game: could not drop the backdrop", traceback.format_exc(), flush=True)


def _end_startup():
    """The game has started: show the 2D layer again and give the loading screen its drawing back, except for the FIRST loading screen after
    sign-in, which flickered on the phone: that one is skipped and the cloud picture stays up through it (the loading screens between areas
    are fine). The picture is always dropped soon (8 s after startup, 4 s after that loading screen begins): it is drawn over the 3D world, so it must never stay."""
    import builtins
    b = getattr(builtins, "base", None)
    try:
        if b is not None:
            b.aspect2d.show()
        cls = _loading_saved.get("cls")
        orig = _loading_saved.get("methods") or {}

        def begin(self, rng, label, gui, tip_category):
            if not _first_block["seen"]:
                _first_block["active"] = True
                return None
            return orig["begin"](self, rng, label, gui, tip_category)

        def end(self):
            if _first_block["active"]:
                _first_block.update(active=False, seen=True)
                _drop_backdrop()
                return (0, 0)
            return orig["end"](self)

        def tick(self):
            if not _first_block["active"]:
                orig["tick"](self)

        def abort(self):
            if _first_block["active"]:
                _first_block.update(active=False, seen=True)
                _drop_backdrop()
                return
            orig["abort"](self)
        cls.begin, cls.end, cls.tick, cls.abort = begin, end, tick, abort
        _drop_backdrop()                      # (nothing is drawn over the game any more; this only clears a leftover from older builds)
    except BaseException:
        print("ios_game: could not end the startup", traceback.format_exc(), flush=True)


_extras = [False]


def _install_extras():
    """The game's window exists now (launch returned): add the helpers that need it."""
    import builtins
    b = getattr(builtins, "base", None)
    if b is None or _extras[0]:
        return
    _extras[0] = True
    try:
        from tta_native import chat, hud
        chat.install(b)
        b.taskMgr.doMethodLater(0.4, lambda task: (hud.ensure(b), hud.anchor_hud(b), task.again)[2], "tta-anchor-hud")
        _resize_game_window()
        set_option("fps", _opts.get("fps", "1"))
    except BaseException:
        print("ios_game: extras not installed", traceback.format_exc(), flush=True)





_converted_tex = set()


def _fix_two_channel_textures():
    """Mipmapped 1/2-channel textures render black on iOS GLES1, and luminance+alpha textures (quick chat panels,
    some GUI frames) came out faint. Use plain linear filtering for all of them, and convert luminance+alpha
    textures to ordinary RGBA so the phone never has to use that format."""
    from panda3d.core import TexturePool, SamplerState, Texture, PNMImage
    tc = TexturePool.find_all_textures()
    n = tc.get_num_textures()
    for i in range(n):
        t = tc.get_texture(i)
        comps = t.get_num_components()
        if comps in (1, 2) and t.uses_mipmaps():
            t.set_minfilter(SamplerState.FT_linear)
        if comps == 2 and t.get_format() == Texture.F_luminance_alpha:
            key = (t.get_name(), t.get_x_size(), t.get_y_size())
            if key in _converted_tex:
                continue
            _converted_tex.add(key)
            try:
                if not t.has_ram_image():
                    t.reload()
                img = PNMImage()
                if t.store(img):
                    rgba = PNMImage(img.get_x_size(), img.get_y_size(), 4)
                    rgba.copy_from(img)
                    if rgba.get_num_channels() == 4 and t.load(rgba):
                        print("converted LA texture to RGBA:", key, flush=True)
            except BaseException:
                print("LA convert failed", key, traceback.format_exc().splitlines()[-1], flush=True)


_tap_state = {"in": False, "n": 0}


def step():
    import builtins
    b = getattr(builtins, "base", None)
    if b is not None:
        try:
            _frames[0] += 1
            if _frames[0] in (1, 2, 3, 30, 120) or _frames[0] % 600 == 0:
                w = getattr(b, "win", None)
                print("FRAME %d size=%s screen=%s" % (_frames[0], (w.get_x_size(), w.get_y_size()) if w else None, _screen), flush=True)
            if _frames[0] == 2:
                try:
                    from panda3d.core import Vec4
                    w = b.win
                    w.set_clear_color_active(True)
                    w.set_clear_color(Vec4(0, 0, 0, 1))
                    w.set_clear_depth_active(True)
                    w.set_clear_stencil_active(True)                  # EAGL's buffer is undefined after presenting: clear all of it every frame
                except BaseException:
                    pass
            if _tap_state["n"] < 80:
                try:
                    w = getattr(b, "win", None)
                    ptr = w.get_pointer(0) if w else None
                    inside = bool(ptr is not None and ptr.get_in_window())
                    if inside and not _tap_state["in"]:
                        _tap_state["n"] += 1
                        print("TAP %d at (%d, %d) in a %dx%d window" % (_tap_state["n"], ptr.get_x(), ptr.get_y(), w.get_x_size(), w.get_y_size()), flush=True)
                    _tap_state["in"] = inside
                except BaseException:
                    _tap_state["n"] = 999
            if _frames[0] % 16 == 0:
                _fit_frame_rate_meter(b)
                _auto_reconnect(b)
                _fix_two_channel_textures()
            b.taskMgr.step()
        except SystemExit:
            raise
        except BaseException:
            if _step_err[0] < 5:
                _step_err[0] += 1
                print("STEP ERROR:", traceback.format_exc(), flush=True)


def send_login_log(server, path):
    if not server or not os.path.isfile(path):
        return "No game log is available yet."
    send_crash_report(server, path, "MANUAL ")
    return "Log queued for sending."


def send_crash_report(server, path, tag=""):
    """The end of the previous run's log (it crashed, or never finished starting) goes to the server's client.log as IOSAPP| lines. Runs in a
    thread so the start screen is not held up; lines that could hold the sign-in are dropped first."""
    def work():
        try:
            data = open(path, "rb").read()[-40000:].decode("utf8", "replace")
            lines = [l for l in data.splitlines() if l.strip() and not any(w in l.lower() for w in ("cookie", "password", "ios_game.launch(", "check_login("))]
            chunk = ""
            for l in lines + [""]:
                if l and len(chunk) + len(l) < 1300:
                    chunk += l + "\n"
                    continue
                if chunk:
                    req = urllib.request.Request(server.rstrip("/") + "/__log", data=("IOSAPP| " + tag + chunk).encode("utf8"), method="POST")
                    urllib.request.urlopen(req, timeout=10).read()
                chunk = (l[:1300] + "\n") if l else ""
        except BaseException:
            pass
    threading.Thread(target=work, daemon=True).start()


# ---- friends list and sticker book, pressed from native buttons on a two-screen phone (see main.m showControls) ----
_hot_logged = set()


def _hot_button(name):
    import builtins
    la = getattr(builtins, "localAvatar", None)
    if la is None:
        return None
    if name == "friends":
        return getattr(la, "bFriendsList", None)
    if name == "book":
        bk = getattr(la, "book", None)
        return getattr(bk, "bookOpenButton", None) if bk is not None else None
    return None


def ui_hotspots():
    """'name,x,y,w,h;...' for the buttons that are on screen now: fractions of the screen, top left origin."""
    import builtins
    b = getattr(builtins, "base", None)
    if b is None:
        return ""
    out = []
    for name in ("friends", "book"):
        try:
            btn = _hot_button(name)
            if btn is None or btn.isEmpty() or btn.isHidden():
                continue
            try:
                base_state = btn.stateNodePath[0]      # the normal look only (the other looks carry text that is not on screen)
            except BaseException:
                base_state = btn
            tb = base_state.getTightBounds(b.render2d)
            if not tb:
                continue
            lo, hi = tb
            x0, x1 = (lo.getX() + 1.0) / 2.0, (hi.getX() + 1.0) / 2.0
            y0, y1 = 1.0 - (hi.getZ() + 1.0) / 2.0, 1.0 - (lo.getZ() + 1.0) / 2.0
            if x1 <= x0 or y1 <= y0 or x1 < 0 or x0 > 1 or y1 < 0 or y0 > 1:
                continue
            if name not in _hot_logged:
                _hot_logged.add(name)
                print("HOTSPOT %s x=%.3f y=%.3f w=%.3f h=%.3f" % (name, x0, y0, x1 - x0, y1 - y0), flush=True)
            out.append("%s,%.4f,%.4f,%.4f,%.4f" % (name, x0, y0, x1 - x0, y1 - y0))
        except BaseException:
            pass
    return ";".join(out)


def ui_press(name):
    try:
        btn = _hot_button(name)
        if btn is None or btn.isEmpty() or btn.isHidden():
            return
        print("HOTSPOT press", name, flush=True)
        btn.commandFunc(None)
    except BaseException:
        print("HOTSPOT press failed", name, traceback.format_exc(), flush=True)


_live = {"pos": 0}


def live_log(server, path):
    """Sends what the log gained since the last call (on the big screen of a two-screen phone, every 15 s) as IOSAPP| LIVE lines."""
    def work():
        try:
            size = os.path.getsize(path)
            if size < _live["pos"]:
                _live["pos"] = 0
            if size == _live["pos"]:
                return
            with open(path, "rb") as f:
                f.seek(max(_live["pos"], size - 14000))
                data = f.read().decode("utf8", "replace")
            _live["pos"] = size
            skip = ("cookie", "password", "ios_game.launch(", "check_login(", "onscreentext.configure", "audio(error)")
            lines = [l for l in data.splitlines() if l.strip() and not any(w in l.lower() for w in skip)]
            chunk = ""
            for l in lines + [""]:
                if l and len(chunk) + len(l) < 1300:
                    chunk += l + "\n"
                    continue
                if chunk:
                    req = urllib.request.Request(server.rstrip("/") + "/__log", data=("IOSAPP| LIVE " + chunk).encode("utf8"), method="POST")
                    urllib.request.urlopen(req, timeout=10).read()
                chunk = (l[:1300] + "\n") if l else ""
        except BaseException:
            pass
    threading.Thread(target=work, daemon=True).start()
