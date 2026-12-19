"""Native gamepad/controller support and smooth analog walking for desktop Panda3D."""

import builtins
import math

from direct.showbase.DirectObject import DirectObject
from panda3d.core import ClockObject, GamepadButton, InputDevice

from .keybinds import is_text_input_active

# Current analog stick deflection (-1..1 for X turn, -1..1 for Y forward)
_analog = [0.0, 0.0]

_WALK_EASING = False
_UP_MOVE, _DOWN_MOVE, _UP_TURN, _DOWN_TURN = 0.16, 0.12, 0.09, 0.07

_ACTION_NAMES = ('control', 'delete', 'insert', 'alt')
_ACTION_OWNERS = frozenset((
    'DistributedCashbotBossCrane',
    'DistCogdoCrane',
    'DistributedBanquetTable',
    'DistributedGolfSpot',
    'DistributedVehicle',
    'DistributedCannonGame',
    'DistributedCogThiefGame',
    'DistributedPairingGame',
    'CogdoMazeLocalPlayer',
    'CogdoFlyingLocalPlayer',
    'DistributedPartyTrampolineActivity',
    'DistributedToonfestTrampolineActivity',
    'DistributedIceGame',
    'ArrowKeys',
))


def shape_axis(x, y, deadzone=0.2, sensitivity=100):
    """Apply radial deadzone and sensitivity scaling (50..160) to an analog stick vector."""
    x = float(x)
    y = float(y)
    mag = math.hypot(x, y)
    if mag <= deadzone or mag == 0.0:
        return (0.0, 0.0)
    norm = min(1.0, (mag - deadzone) / (1.0 - deadzone))
    scale = max(0.5, min(1.6, float(sensitivity) / 100.0))
    shaped = min(1.0, pow(norm, 1.0 / scale))
    factor = shaped / mag
    return (
        max(-1.0, min(1.0, x * factor)),
        max(-1.0, min(1.0, y * factor)),
    )


def install_smooth_walk():
    """Patch GravityWalker.handleAvatarControls so analog stick deflection scales walk/turn speed."""
    from direct.controls import GravityWalker as _gravity_walker

    GravityWalker = _gravity_walker.GravityWalker
    if getattr(GravityWalker, '_native_smooth_walk', False):
        return
    input_state = _gravity_walker.inputState
    orig = GravityWalker.handleAvatarControls

    def ramp(val, target, dt, up, down):
        if not _WALK_EASING:
            return target
        rate = up if abs(target) > abs(val) or (target and val * target < 0) else down
        step = dt / rate
        if val < target:
            return min(target, val + step)
        return max(target, val - step)

    def handle(self, task):
        st = self.__dict__.setdefault('_native_smooth', [0.0, 0.0])
        dt = min(ClockObject.getGlobalClock().getDt(), 0.1)
        isset = input_state.isSet
        fw, rv = isset('forward'), isset('reverse')
        tl, tr = isset('turnLeft'), isset('turnRight')
        autorun = False
        try:
            la = getattr(builtins, 'localAvatar', None)
            if la and la.getAutoRun():
                fw, rv = True, False
                autorun = True
        except Exception:
            pass
        tf = 1.0 if fw else (-1.0 if rv else 0.0)
        tt = 1.0 if tl else (-1.0 if tr else 0.0)
        ax, ay = _analog[0], _analog[1]
        if ay and not autorun:
            tf = max(-1.0, min(1.0, ay))
        if ax:
            tt = max(-1.0, min(1.0, -ax))
        st[0] = ramp(st[0], tf, dt, _UP_MOVE, _DOWN_MOVE)
        st[1] = ramp(st[1], tt, dt, _UP_TURN, _DOWN_TURN)
        held = {
            'forward': st[0] > 0.0,
            'reverse': st[0] < 0.0,
            'turnLeft': st[1] > 0.0,
            'turnRight': st[1] < 0.0,
        }
        fs = self.avatarControlForwardSpeed
        rs = self.avatarControlReverseSpeed
        ts = self.avatarControlRotateSpeed
        self.avatarControlForwardSpeed = fs * abs(st[0])
        self.avatarControlReverseSpeed = rs * abs(st[0])
        self.avatarControlRotateSpeed = ts * abs(st[1])

        def fake(name):
            if name in held:
                return held[name]
            return isset(name)

        input_state.isSet = fake
        try:
            return orig(self, task)
        finally:
            del input_state.isSet
            self.avatarControlForwardSpeed = fs
            self.avatarControlReverseSpeed = rs
            self.avatarControlRotateSpeed = ts

    GravityWalker.handleAvatarControls = handle
    GravityWalker._native_smooth_walk = True


def _send_keys(names, down):
    messenger = getattr(builtins, 'messenger', None)
    if messenger is None:
        return
    for name in names:
        messenger.send(name if down else (name + '-up'))


def _active_action_key():
    """Detect whether a boss crane, banquet table, cannon, or minigame wants an action key."""
    messenger = getattr(builtins, 'messenger', None)
    if messenger is None:
        return None
    for name in _ACTION_NAMES:
        who = messenger.whoAccepts(name)
        if not who:
            continue
        for entry in list(who.values()):
            owner = getattr(entry[0], '__self__', None)
            if owner is not None and type(owner).__name__ in _ACTION_OWNERS:
                return name
    return None


def _tug_active():
    base = getattr(builtins, 'base', None)
    cr = getattr(base, 'cr', None)
    for do in list(getattr(cr, 'doId2do', {}).values()):
        if type(do).__name__ == 'DistributedTugOfWarGame':
            return True
    return False


def _slingshot_active():
    base = getattr(builtins, 'base', None)
    cr = getattr(base, 'cr', None)
    for do in list(getattr(cr, 'doId2do', {}).values()):
        if type(do).__name__ == 'DistributedTargetGame':
            return True
    return False


class GamepadController(DirectObject):
    """Reads native Panda3D gamepads and maps sticks/buttons to Toontown controls."""

    _DIR_KEYS = {
        'forward': ('arrow_up', 'w'),
        'reverse': ('arrow_down', 's'),
        'turnLeft': ('arrow_left', 'a'),
        'turnRight': ('arrow_right', 'd'),
    }

    def __init__(self, get_sensitivity=None):
        DirectObject.__init__(self)
        self._get_sensitivity = get_sensitivity or (lambda: 100)
        self._base = None
        self._devices = []
        self._dirs = {'forward': False, 'reverse': False, 'turnLeft': False, 'turnRight': False}
        self._jump = False
        self._action_key = None
        self._lb_tug = False
        self._rb_tug = False
        self._prev_buttons = {}

    def attach(self, base):
        self._base = base
        install_smooth_walk()
        self._refresh_devices()
        self.accept('connect-device', self._on_connect)
        self.accept('disconnect-device', self._on_disconnect)
        self._sync_poll_task()

    def _sync_poll_task(self):
        mgr = getattr(self._base, 'taskMgr', None)
        if mgr is None:
            return
        if self._devices:
            if not mgr.hasTaskNamed('native-gamepad-poll'):
                mgr.add(self._poll_task, 'native-gamepad-poll')
        else:
            mgr.remove('native-gamepad-poll')

    def _on_connect(self, device):
        if getattr(device, 'device_class', None) == InputDevice.DeviceClass.gamepad:
            if device not in self._devices:
                self._devices.append(device)
                self._sync_poll_task()

    def _on_disconnect(self, device):
        if device in self._devices:
            self._devices.remove(device)
        if not self._devices:
            self.release_all()
            self._sync_poll_task()

    def _refresh_devices(self):
        mgr = getattr(self._base, 'devices', None)
        if mgr is None:
            return
        try:
            devs = mgr.getDevices(InputDevice.DeviceClass.gamepad)
        except Exception:
            devs = []
        for dev in devs:
            if dev not in self._devices:
                self._devices.append(dev)
                try:
                    self._base.attachInputDevice(dev)
                except Exception:
                    pass

    def _active_device(self):
        for dev in self._devices:
            if getattr(dev, 'connected', True):
                return dev
        return None

    def _poll_task(self, task):
        dev = self._active_device()
        self.poll_device(dev)
        return task.cont

    def _read_axis(self, dev, axis):
        try:
            state = dev.findAxis(axis)
            return float(state.value) if state is not None else 0.0
        except Exception:
            return 0.0

    def _read_button(self, dev, button):
        try:
            state = dev.findButton(button)
            return bool(state.pressed) if state is not None else False
        except Exception:
            return False

    def _set_dir(self, name, down):
        down = bool(down)
        try:
            from direct.showbase.InputStateGlobal import inputState
            inputState.set(name, down, 'native-gamepad')
        except Exception:
            pass
        if self._dirs[name] != down:
            self._dirs[name] = down
            _send_keys(self._DIR_KEYS[name], down)

    def release_all(self):
        _analog[0], _analog[1] = 0.0, 0.0
        for name in list(self._dirs):
            if self._dirs[name]:
                self._set_dir(name, False)
        if self._jump:
            self._jump = False
            try:
                from direct.showbase.InputStateGlobal import inputState
                inputState.set('jump', False, 'native-gamepad')
            except Exception:
                pass
            _send_keys(('control', 'space'), False)
        if self._action_key:
            _send_keys((self._action_key,), False)
            self._action_key = None
        if self._lb_tug:
            self._lb_tug = False
            _send_keys(('a', 'arrow_left'), False)
        if self._rb_tug:
            self._rb_tug = False
            _send_keys(('d', 'arrow_right'), False)
        self._prev_buttons.clear()

    def poll_device(self, dev):
        """Process one frame of controller input (also callable directly in unit tests)."""
        if dev is None or is_text_input_active():
            self.release_all()
            return

        raw_x = self._read_axis(dev, InputDevice.Axis.left_x)
        raw_y = self._read_axis(dev, InputDevice.Axis.left_y)
        sens = self._get_sensitivity()
        ax, ay = shape_axis(raw_x, raw_y, deadzone=0.2, sensitivity=sens)
        _analog[0], _analog[1] = ax, ay

        d_up = self._read_button(dev, GamepadButton.dpadUp())
        d_down = self._read_button(dev, GamepadButton.dpadDown())
        d_left = self._read_button(dev, GamepadButton.dpadLeft())
        d_right = self._read_button(dev, GamepadButton.dpadRight())

        self._set_dir('forward', d_up or raw_y > 0.35)
        self._set_dir('reverse', d_down or raw_y < -0.35)
        self._set_dir('turnLeft', d_left or raw_x < -0.35)
        self._set_dir('turnRight', d_right or raw_x > 0.35)

        a_down = self._read_button(dev, GamepadButton.faceA())
        if a_down != self._jump:
            self._jump = a_down
            try:
                from direct.showbase.InputStateGlobal import inputState
                inputState.set('jump', a_down, 'native-gamepad')
            except Exception:
                pass
            _send_keys(('control', 'space'), a_down)

        b_down = self._read_button(dev, GamepadButton.faceB())
        if b_down and self._action_key is None:
            key = 'arrow_down' if _slingshot_active() else (_active_action_key() or 'delete')
            self._action_key = key
            _send_keys((key,), True)
        elif not b_down and self._action_key is not None:
            _send_keys((self._action_key,), False)
            self._action_key = None

        x_down = self._read_button(dev, GamepadButton.faceX())
        if x_down and not self._prev_buttons.get('x', False):
            la = getattr(builtins, 'localAvatar', None)
            if la is not None:
                try:
                    la.nextCameraPos(1)
                except Exception:
                    pass
        self._prev_buttons['x'] = x_down

        y_down = self._read_button(dev, GamepadButton.faceY())
        if y_down and not self._prev_buttons.get('y', False):
            _send_keys(('end',), True)
            _send_keys(('end',), False)
        self._prev_buttons['y'] = y_down

        lb_down = self._read_button(dev, GamepadButton.lshoulder())
        rb_down = self._read_button(dev, GamepadButton.rshoulder())
        if (lb_down or rb_down or self._lb_tug or self._rb_tug) and _tug_active():
            if lb_down != self._lb_tug:
                self._lb_tug = lb_down
                _send_keys(('a', 'arrow_left'), lb_down)
            if rb_down != self._rb_tug:
                self._rb_tug = rb_down
                _send_keys(('d', 'arrow_right'), rb_down)
        else:
            if self._lb_tug:
                self._lb_tug = False
                _send_keys(('a', 'arrow_left'), False)
            if self._rb_tug:
                self._rb_tug = False
                _send_keys(('d', 'arrow_right'), False)
            if lb_down and not self._prev_buttons.get('lb', False):
                _send_keys(('home',), True)
                _send_keys(('home',), False)
            if rb_down and not self._prev_buttons.get('rb', False):
                _send_keys(('f7',), True)
                _send_keys(('f7',), False)
        self._prev_buttons['lb'] = lb_down
        self._prev_buttons['rb'] = rb_down

        start_down = self._read_button(dev, GamepadButton.start())
        if start_down and not self._prev_buttons.get('start', False):
            _send_keys(('f8',), True)
            _send_keys(('f8',), False)
        self._prev_buttons['start'] = start_down

        back_down = self._read_button(dev, GamepadButton.back())
        if back_down != self._prev_buttons.get('back', False):
            _send_keys(('alt',), back_down)
        self._prev_buttons['back'] = back_down
