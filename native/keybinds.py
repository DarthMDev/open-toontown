"""Keyboard remapping and WASD preset support matching shared/settings-spec.json."""

import builtins
import weakref

from direct.showbase.DirectObject import DirectObject

KEY_ACTIONS = (
    ('fwd', 'Walk forward', 'arrow_up'),
    ('back', 'Walk back', 'arrow_down'),
    ('left', 'Turn left', 'arrow_left'),
    ('right', 'Turn right', 'arrow_right'),
    ('jump', 'Jump', 'control'),
    ('pie', 'Throw pie', 'delete'),
    ('tasks', 'Tasks', 'end'),
    ('gags', 'Gags', 'home'),
    ('map', 'Map', 'alt'),
    ('book', 'Shticker Book', 'f8'),
    ('friends', 'Friends', 'f7'),
    ('camera', 'Camera view', 'tab'),
)

WASD_MAP = {
    'w': 'fwd',
    's': 'back',
    'a': 'left',
    'd': 'right',
    'space': 'jump',
}

ACTION_TO_GAME_KEY = {action_id: game_key for action_id, _label, game_key in KEY_ACTIONS}
ACTION_LABELS = {action_id: label for action_id, label, _game_key in KEY_ACTIONS}

ACTION_INPUT_STATE = {
    'fwd': 'forward',
    'back': 'reverse',
    'left': 'turnLeft',
    'right': 'turnRight',
    'jump': 'jump',
}

_CHAT_OPEN_STATES = frozenset((
    'normalChat',
    'whiteListOpenChat',
    'whiteListAvatarChat',
    'whiteListPlayerChat',
    'whisperChat',
    'whisperChatPlayer',
))

_IGNORED_CAPTURE_KEYS = frozenset(('mouse1', 'mouse2', 'mouse3', 'wheel_up', 'wheel_down'))

_entries = []


def hook_entries():
    """Track DirectEntry instances via weakrefs so keybinds/gamepad skip input while typing."""
    try:
        from direct.gui import DirectEntry as DE
    except Exception:
        return
    cls = DE.DirectEntry
    if getattr(cls, '_native_hooked', False):
        return
    orig_init = cls.__init__

    def init(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        _entries.append(weakref.ref(self))

    cls.__init__ = init
    cls._native_hooked = True


def _prune_and_check_entry_focus():
    alive = []
    focused = False
    for ref in _entries:
        entry = ref()
        if entry is None:
            continue
        try:
            if entry.isEmpty():
                continue
        except Exception:
            continue
        alive.append(ref)
        try:
            if entry['focus']:
                focused = True
        except Exception:
            pass
    _entries[:] = alive
    return focused


def is_text_input_active():
    """Return True when typed chat or any DirectEntry has keyboard focus."""
    try:
        la = getattr(builtins, 'localAvatar', None)
        cm = getattr(la, 'chatMgr', None)
        if cm is not None and getattr(cm, 'fsm', None) is not None:
            state = cm.fsm.getCurrentState()
            if state is not None and state.getName() in _CHAT_OPEN_STATES:
                return True
    except Exception:
        pass
    return _prune_and_check_entry_focus()


class KeyRemapper(DirectObject):
    """Maps custom keyboard keys to Toontown actions and provides an in-game DirectGUI dialog."""

    def __init__(self, initial_keymap=None, on_change=None):
        DirectObject.__init__(self)
        self.keymap = {}
        if isinstance(initial_keymap, dict):
            for key, action_id in initial_keymap.items():
                if action_id in ACTION_TO_GAME_KEY and key:
                    self.keymap[str(key).lower()] = action_id
        self._on_change = on_change
        self._base = None
        self._held = {}  # custom_key -> action_id
        self._forwarding = False
        self._dialog = None
        self._action_buttons = {}
        self._capturing_action = None
        self._prev_button_down_event = ''
        self._capture_bt = None

    def to_dict(self):
        return dict(self.keymap)

    def get_binding_for(self, action_id):
        """Return custom keys currently bound to action_id."""
        return [key for key, aid in self.keymap.items() if aid == action_id]

    def set_binding(self, action_id, custom_key):
        """Bind custom_key to action_id, removing prior bindings for that key and action."""
        if action_id not in ACTION_TO_GAME_KEY:
            raise ValueError('Unknown key action: %s' % action_id)
        norm_key = str(custom_key).strip().lower()
        if not norm_key:
            return
        for key in [k for k, aid in self.keymap.items() if aid == action_id or k == norm_key]:
            self.keymap.pop(key, None)
        self.keymap[norm_key] = action_id
        self._notify_change()

    def clear_binding(self, action_id):
        for key in [k for k, aid in self.keymap.items() if aid == action_id]:
            self.keymap.pop(key, None)
        self._notify_change()

    def apply_wasd(self):
        """Set the WASD + Space movement/jump preset without wiping other custom keys."""
        self.release_all()
        for action_id in set(WASD_MAP.values()):
            for key in [k for k, aid in self.keymap.items() if aid == action_id]:
                self.keymap.pop(key, None)
        for key, action_id in WASD_MAP.items():
            self.keymap.pop(key, None)
            self.keymap[key] = action_id
        self._notify_change()

    def reset_defaults(self):
        """Clear all custom remappings so the stock Toontown keys are used directly."""
        self.release_all()
        self.keymap.clear()
        self._notify_change()

    def _notify_change(self):
        self._rebind_listeners()
        if self._on_change is not None:
            self._on_change(dict(self.keymap))

    def attach(self, base):
        self._base = base
        hook_entries()
        self.accept('window-event', self._on_window_event)
        self._rebind_listeners()

    def _on_window_event(self, win):
        try:
            if not win.getProperties().getForeground():
                self.release_all()
        except Exception:
            pass

    def _rebind_listeners(self):
        self.ignoreAll()
        if self._base is not None:
            self.accept('window-event', self._on_window_event)
        for custom_key, action_id in list(self.keymap.items()):
            game_key = ACTION_TO_GAME_KEY.get(action_id)
            if not game_key or custom_key == game_key:
                continue
            self.accept(custom_key, self._on_key, [custom_key, action_id, True])
            self.accept(custom_key + '-up', self._on_key, [custom_key, action_id, False])

    def _dispatch_action(self, action_id, down):
        game_key = ACTION_TO_GAME_KEY.get(action_id)
        if not game_key:
            return
        state_name = ACTION_INPUT_STATE.get(action_id)
        if state_name:
            try:
                from direct.showbase.InputStateGlobal import inputState
                inputState.set(state_name, bool(down), 'native-keybind')
            except Exception:
                pass
        messenger = getattr(builtins, 'messenger', None)
        if messenger is not None:
            event_name = game_key if down else (game_key + '-up')
            self._forwarding = True
            try:
                messenger.send(event_name)
            finally:
                self._forwarding = False

    def _on_key(self, custom_key, action_id, down):
        if self._forwarding or self._capturing_action is not None:
            return
        if down:
            if is_text_input_active():
                return
            if self._held.get(custom_key) == action_id:
                return
            self._held[custom_key] = action_id
            self._dispatch_action(action_id, True)
        else:
            if custom_key in self._held:
                held_action = self._held.pop(custom_key)
                self._dispatch_action(held_action, False)

    def release_all(self):
        """Release every currently held remapped key so movement never sticks."""
        for custom_key, action_id in list(self._held.items()):
            self._held.pop(custom_key, None)
            self._dispatch_action(action_id, False)

    def open_dialog(self):
        """Display the in-game DirectGUI Keyboard keys configuration dialog."""
        if self._dialog is not None:
            self._refresh_dialog()
            self._dialog.show()
            return
        from direct.gui import DirectGuiGlobals as DGG
        from direct.gui.DirectGui import DirectButton, DirectFrame, DirectLabel
        from panda3d.core import TextNode

        try:
            gui_button = builtins.loader.loadModel('phase_3/models/gui/quit_button')
            btn_images = (
                gui_button.find('**/QuitBtn_UP'),
                gui_button.find('**/QuitBtn_DN'),
                gui_button.find('**/QuitBtn_RLVR'),
            )
        except Exception:
            gui_button = None
            btn_images = None

        parent = getattr(builtins, 'aspect2d', None)
        frame = DirectFrame(
            parent=parent,
            relief=DGG.RIDGE,
            borderWidth=(0.015, 0.015),
            frameColor=(0.96, 0.91, 0.76, 0.98),
            frameSize=(-0.82, 0.82, -0.84, 0.84),
            pos=(0, 0, 0),
        )
        frame.setBin('gui-popup', 50)

        DirectLabel(
            parent=frame,
            relief=None,
            text='Keyboard Keys',
            text_scale=0.075,
            text_fg=(0.15, 0.1, 0.02, 1),
            pos=(0, 0, 0.73),
        )
        DirectLabel(
            parent=frame,
            relief=None,
            text="Click an action, then press the key you want. The game's own keys keep working too.",
            text_scale=0.04,
            text_fg=(0.25, 0.2, 0.1, 1),
            text_wordwrap=34,
            pos=(0, 0, 0.64),
        )

        self._action_buttons = {}
        top_z = 0.50
        step_z = 0.092
        for idx, (action_id, label, _default_key) in enumerate(KEY_ACTIONS):
            z = top_z - idx * step_z
            DirectLabel(
                parent=frame,
                relief=None,
                text=label,
                text_align=TextNode.ALeft,
                text_scale=0.046,
                text_fg=(0.15, 0.1, 0.02, 1),
                pos=(-0.70, 0, z - 0.012),
            )
            btn_kwargs = {
                'parent': frame,
                'text': '',
                'text_scale': 0.042,
                'text_pos': (0, -0.014),
                'textMayChange': 1,
                'pos': (0.36, 0, z),
                'command': self._start_capture,
                'extraArgs': [action_id],
            }
            if btn_images is not None:
                btn_kwargs['relief'] = None
                btn_kwargs['image'] = btn_images
                btn_kwargs['image_scale'] = (0.95, 1, 0.82)
            else:
                btn_kwargs['relief'] = DGG.RAISED
                btn_kwargs['frameSize'] = (-0.28, 0.28, -0.036, 0.036)
            self._action_buttons[action_id] = DirectButton(**btn_kwargs)

        def _footer_btn(text, x, cmd):
            kw = {
                'parent': frame,
                'text': text,
                'text_scale': 0.042,
                'text_pos': (0, -0.014),
                'pos': (x, 0, -0.73),
                'command': cmd,
            }
            if btn_images is not None:
                kw['relief'] = None
                kw['image'] = btn_images
                kw['image_scale'] = (0.88, 1, 0.9)
            else:
                kw['relief'] = DGG.RAISED
                kw['frameSize'] = (-0.24, 0.24, -0.04, 0.04)
            return DirectButton(**kw)

        _footer_btn('Use WASD + Space', -0.48, self._on_wasd_clicked)
        _footer_btn("Use game's keys", 0.0, self._on_reset_clicked)
        _footer_btn('Done', 0.50, self.close_dialog)

        if gui_button is not None:
            gui_button.removeNode()
        self._dialog = frame
        self._refresh_dialog()

    def _format_binding(self, action_id):
        custom = self.get_binding_for(action_id)
        default_key = ACTION_TO_GAME_KEY[action_id]
        if custom:
            return ', '.join(k.upper() for k in custom)
        return 'Default (%s)' % default_key

    def _refresh_dialog(self):
        for action_id, btn in self._action_buttons.items():
            if self._capturing_action == action_id:
                btn['text'] = 'Press key... (Esc)'
            else:
                btn['text'] = self._format_binding(action_id)

    def _start_capture(self, action_id):
        self._stop_capture()
        self._capturing_action = action_id
        self._refresh_dialog()
        if self._base is not None and getattr(self._base, 'buttonThrowers', None):
            bt = self._base.buttonThrowers[0].node()
            self._capture_bt = bt
            self._prev_button_down_event = bt.getButtonDownEvent()
            bt.setButtonDownEvent('native-key-capture')
            self.accept('native-key-capture', self._on_capture_key)

    def _stop_capture(self):
        self.ignore('native-key-capture')
        if self._capture_bt is not None:
            try:
                self._capture_bt.setButtonDownEvent(self._prev_button_down_event or '')
            except Exception:
                pass
            self._capture_bt = None
        self._capturing_action = None

    def _on_capture_key(self, button_name):
        action_id = self._capturing_action
        key = str(button_name or '').strip().lower()
        if key in _IGNORED_CAPTURE_KEYS:
            return
        self._stop_capture()
        if key and key != 'escape' and action_id is not None:
            self.set_binding(action_id, key)
        self._refresh_dialog()

    def _on_wasd_clicked(self):
        self._stop_capture()
        self.apply_wasd()
        self._refresh_dialog()

    def _on_reset_clicked(self):
        self._stop_capture()
        self.reset_defaults()
        self._refresh_dialog()

    def close_dialog(self):
        self._stop_capture()
        if self._dialog is not None:
            self._dialog.destroy()
            self._dialog = None
        self._action_buttons = {}
