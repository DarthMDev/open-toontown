"""Native desktop implementation of builtins.ttaDevice for OptionsPage Device tab & ToonBase."""

import json
import os
import subprocess
import sys

from panda3d.core import WindowProperties, loadPrcFileData

from .gamepad import GamepadController
from .keybinds import KeyRemapper
from .paths import get_user_data_dir

_WINDOW_SIZES = (
    ('1280x720', '1280x720'),
    ('1600x900', '1600x900'),
    ('1920x1080', '1920x1080'),
    ('2560x1440', '2560x1440'),
)

_TEXT_SIZES = (
    ('75', '75%'),
    ('100', '100%'),
    ('125', '125%'),
    ('150', '150%'),
    ('175', '175%'),
    ('200', '200%'),
)

_COG_FONT_SIZES = (
    ('100', '100%'),
    ('125', '125%'),
    ('150', '150%'),
    ('175', '175%'),
    ('200', '200%'),
)

_TEXTURE_QUALITIES = (
    ('auto', 'Auto'),
    ('hd', 'Full HD'),
    ('standard', 'Standard'),
)

_DEFAULTS = {
    'window_mode': 'window',
    'window_size': '1280x720',
    'smooth_edges': '1',
    'texture_quality': 'auto',
    'fps': '1',
    'volume': '100',
    'toon_talk_text_size': '100',
    'cog_level_font_size': '100',
    'stick_sensitivity': '100',
}


def _parse_size(raw):
    try:
        parts = str(raw).lower().split('x', 1)
        w, h = int(parts[0]), int(parts[1])
        if w >= 320 and h >= 240:
            return (w, h)
    except Exception:
        pass
    return (1280, 720)


class NativeDeviceSettings:
    """Provides desktop-appropriate settings rows and persistence for OptionsPage.DeviceTabPage."""

    def __init__(self, settings_path=None):
        if settings_path is None:
            settings_path = os.path.join(get_user_data_dir(), 'device_settings.json')
        self.settings_path = os.path.abspath(settings_path)
        self._data = dict(_DEFAULTS)
        self._keymap = {}
        self._base = None
        self._load()
        self.key_remapper = KeyRemapper(self._keymap, on_change=self._save_keymap)
        self.gamepad = GamepadController(get_sensitivity=lambda: int(self.get('stick_sensitivity')))

    def _load(self):
        try:
            with open(self.settings_path, 'r', encoding='utf-8') as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                for key, default in _DEFAULTS.items():
                    if key in raw:
                        self._data[key] = str(raw[key])
                if isinstance(raw.get('keymap'), dict):
                    self._keymap = dict(raw['keymap'])
        except (OSError, ValueError):
            pass

    def _save(self):
        parent = os.path.dirname(self.settings_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = dict(self._data)
        payload['keymap'] = self.key_remapper.to_dict() if hasattr(self, 'key_remapper') else self._keymap
        with open(self.settings_path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2, sort_keys=True)

    def _save_keymap(self, keymap):
        self._keymap = dict(keymap)
        self._save()

    def rows(self):
        """Return the desktop Device tab rows (max 11, matching DeviceTabPage)."""
        return [
            {
                'section': 'Display',
                'id': 'window_mode',
                'type': 'choice',
                'label': 'Window',
                'hint': 'Full screen or a window (F11 does the same)',
                'choices': [['window', 'Window'], ['full', 'Full screen']],
                'restart': '',
            },
            {
                'section': 'Display',
                'id': 'window_size',
                'type': 'choice',
                'label': 'Window size',
                'hint': 'Used while it is a window',
                'choices': [list(pair) for pair in _WINDOW_SIZES],
                'restart': '',
            },
            {
                'section': 'Display',
                'id': 'smooth_edges',
                'type': 'choice',
                'label': 'Smooth edges',
                'hint': 'Softens jagged lines; off is faster',
                'choices': [['1', 'On'], ['0', 'Off']],
                'restart': 'Smooth edges changes when the game restarts.',
            },
            {
                'section': 'Display',
                'id': 'texture_quality',
                'type': 'choice',
                'label': 'Textures',
                'hint': 'Full HD uses the restoration texture pack when your device has enough RAM',
                'choices': [list(pair) for pair in _TEXTURE_QUALITIES],
                'restart': 'Texture quality changes when the game restarts.',
            },
            {
                'section': 'Display',
                'id': 'fps',
                'type': 'choice',
                'label': 'Speed counter',
                'hint': 'The FPS number at the top',
                'choices': [['1', 'Show'], ['0', 'Hide']],
                'restart': '',
            },
            {
                'section': 'Sound',
                'id': 'volume',
                'type': 'slider',
                'label': 'Volume',
                'min': 0,
                'max': 100,
            },
            {
                'section': 'Display',
                'id': 'toon_talk_text_size',
                'type': 'choice',
                'label': 'Toon Talk size',
                'choices': [list(pair) for pair in _TEXT_SIZES],
                'restart': '',
            },
            {
                'section': 'Display',
                'id': 'cog_level_font_size',
                'type': 'choice',
                'label': 'Cog level size',
                'choices': [list(pair) for pair in _COG_FONT_SIZES],
                'restart': '',
            },
            {
                'section': 'Controls',
                'id': 'stick_sensitivity',
                'type': 'slider',
                'label': 'Controller stick',
                'min': 50,
                'max': 160,
            },
            {
                'section': 'Controls',
                'id': 'keys',
                'type': 'page',
                'label': 'Keyboard keys',
            },
        ]

    def get(self, row_id):
        if row_id not in _DEFAULTS:
            return ''
        val = str(self._data.get(row_id, _DEFAULTS[row_id]))
        if row_id == 'texture_quality' and val not in ('auto', 'hd', 'standard'):
            return _DEFAULTS[row_id]
        if row_id == 'toon_talk_text_size' and val not in ('75', '100', '125', '150', '175', '200'):
            return _DEFAULTS[row_id]
        if row_id == 'cog_level_font_size' and val not in ('100', '125', '150', '175', '200'):
            return _DEFAULTS[row_id]
        return val

    def set(self, row_id, value):
        if row_id not in _DEFAULTS:
            return
        val = str(value)
        if row_id == 'texture_quality' and val not in ('auto', 'hd', 'standard'):
            val = 'auto'
        elif row_id == 'volume':
            val = str(max(0, min(100, int(float(val)))))
        elif row_id == 'stick_sensitivity':
            val = str(max(50, min(160, int(float(val)))))
        self._data[row_id] = val
        self._save()
        self._apply_live(row_id)

    def open(self, what):
        if what == 'keys':
            self.key_remapper.open_dialog()

    def restart(self):
        """Restart the game cleanly, or exit with code 42 when managed by the launcher."""
        if os.environ.get('OT_LAUNCHER_MANAGED') == '1':
            if self._base is not None:
                try:
                    self._base.exitShow(42)
                except SystemExit:
                    pass
            sys.exit(42)
        try:
            subprocess.Popen([sys.executable] + sys.argv[1:])
        except Exception:
            pass
        if self._base is not None:
            try:
                self._base.userExit()
            except SystemExit:
                pass
        sys.exit(0)

    def apply_startup_prc(self):
        """Apply window, multisampling, and FPS meter PRC vars before ShowBase opens the window."""
        w, h = _parse_size(self.get('window_size'))
        full = self.get('window_mode') == 'full'
        smooth = self.get('smooth_edges') != '0'
        fps = self.get('fps') != '0'
        lines = [
            'win-size %d %d' % (w, h),
            'fullscreen %s' % ('#t' if full else '#f'),
            'framebuffer-multisample %s' % ('1' if smooth else '0'),
            'multisamples %s' % ('4' if smooth else '0'),
            'show-frame-rate-meter %s' % ('#t' if fps else '#f'),
        ]
        loadPrcFileData('native-device-startup', '\n'.join(lines))

    def attachBase(self, base):
        """Bind live settings, F11/Alt+Enter toggle, key remapper, and gamepad onto ToonBase."""
        self._base = base
        self._apply_live('fps')
        self._apply_live('volume')
        base.accept('f11', self.toggle_fullscreen)
        base.accept('alt-enter', self.toggle_fullscreen)
        self.key_remapper.attach(base)
        self.gamepad.attach(base)

    def toggle_fullscreen(self):
        nxt = 'window' if self.get('window_mode') == 'full' else 'full'
        self.set('window_mode', nxt)

    def _apply_live(self, row_id):
        base = self._base
        if base is None:
            return
        if row_id in ('window_mode', 'window_size') and getattr(base, 'win', None) is not None:
            full = self.get('window_mode') == 'full'
            w, h = _parse_size(self.get('window_size'))
            wp = WindowProperties()
            wp.setFullscreen(full)
            if not full:
                wp.setSize(w, h)
            base.win.requestProperties(wp)
        elif row_id == 'fps':
            show = self.get('fps') != '0'
            try:
                base.setFrameRateMeter(show)
            except Exception:
                pass
        elif row_id == 'volume':
            vol = max(0.0, min(1.0, float(self.get('volume')) / 100.0))
            if getattr(base, 'musicManager', None) is not None:
                try:
                    base.musicManager.setVolume(0.65 * vol)
                except Exception:
                    pass
            for sfx_mgr in getattr(base, 'sfxManagerList', ()) or ():
                try:
                    sfx_mgr.setVolume(vol)
                except Exception:
                    pass
        elif row_id in ('toon_talk_text_size', 'cog_level_font_size'):
            if hasattr(base, '_updateTextSizes'):
                try:
                    base._updateTextSizes()
                except Exception:
                    pass
