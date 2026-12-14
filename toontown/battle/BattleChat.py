"""Screen-edge fallback for already delivered public chat in one local battle."""

from dataclasses import dataclass

from panda3d.otp import MarginManager, NametagGlobals, WhisperPopup
from otp.otpbase import OTPGlobals


@dataclass
class _Message:
    toon: object
    text: str
    received: float
    expires: float
    popup: object = None


class BattleChat:
    slots = 3
    maxMessages = 12

    def __init__(self, battle):
        self.battle = battle
        self.messages = {}
        self.taskName = battle.taskName('public-battle-chat')
        self.manager = None
        self.panel = None
        self.bounds = None

    def _canShow(self, toon):
        local = getattr(base, 'localAvatar', None)
        return (local is not None and local is not toon and getattr(local, '_battleChat', None) is self
                and local in self.battle.toons and local not in self.battle.runningToons
                and toon in self.battle.toons and toon not in self.battle.runningToons
                and self.battle.cr.doId2do.get(toon.doId) is toon and not toon.isDisabled()
                and toon.doId not in local.ignoreList
                and not self.battle.cr.avatarFriendsManager.checkIgnored(toon.doId))

    def receive(self, toon, text):
        if not text or len(self.messages) >= self.maxMessages or not self._canShow(toon):
            return None
        if not self.messages:
            taskMgr.doMethodLater(0.1, self._update, self.taskName)
        token = object()
        now = globalClock.getFrameTime()
        self.messages[token] = _Message(toon, text, now, now + max(4.0, min(12.0, len(text) * 0.5)))
        return token

    def _update(self, task):
        now = globalClock.getFrameTime()
        if self.manager is not None:
            self._layout()
        for token, message in list(self.messages.items()):
            if now >= message.expires or not self._canShow(message.toon):
                self._remove(token)
            elif message.popup is None and now - message.received >= 0.15:
                readable = message.toon.nametag.getBattleChatReadability(token)
                if readable is False or (readable is True and NametagGlobals.getOnscreenChatForced()):
                    self._show(message, now)
        if self.messages:
            return task.again
        self._removePanel()
        return task.done

    def _show(self, message, now):
        active = sum(m.popup is not None and m.expires > now for m in self.messages.values())
        if self.manager is None:
            self.manager = MarginManager(ordered=True)
            self.panel = base.aspect2d.attachNewNode(self.manager, -1)
        self._layout(active + 1)
        if active >= self.manager.getNumCells():
            return  # leave the original message pending while a slot is busy
        font = message.toon.nametag.getChatFont() or OTPGlobals.getInterfaceFont()
        try:
            message.popup = WhisperPopup(
                '%s: %s' % (message.toon.getName(), message.text),
                font, WhisperPopup.WTNormal, public_chat=True)
        except TypeError:
            message.popup = WhisperPopup(
                '%s: %s' % (message.toon.getName(), message.text),
                font, WhisperPopup.WTNormal)
        message.popup.manage(self.manager)
        message.expires = max(message.expires, now + 4.0)

    def _chatAreas(self, hasFallback):
        """Keep custom stock chat and the battle fallback separate when both are showing."""
        area = NametagGlobals.get_safe_chat_area()
        left, right, bottom, top = area
        state = self.battle.townBattle.fsm.getCurrentState()
        inventory = getattr(getattr(base, 'localAvatar', None), 'inventory', None)
        choosing_gag = inventory is not None and not inventory.isHidden() and inventory.activateMode == 'battle'
        share = hasFallback and base.marginManager.has_custom_chat()
        if choosing_gag or (state is not None and state.getName() in ('ChooseCog', 'ChooseToon', 'Fire')):
            # The tray reaches x +/-1.053 and z 0.603. The upper strip
            # stays right of the chat buttons and left of the battle timer.
            upper_left = max(left, base.a2dTopLeft.getX() + 0.51)
            upper = (upper_left, max(upper_left, min(right, 0.92)), max(0.63, bottom), base.a2dTopRight.getZ() - 0.025)
            if right - 1.09 >= 0.54:
                return (1.09, right, bottom, base.a2dTopRight.getZ() - 0.30), upper, 1
            if share:
                left, right, bottom, top = upper
                middle = (left + right) * 0.5
                return (middle + 0.02, right, bottom, top), (left, middle - 0.02, bottom, top), 1
            return upper, upper, 1
        if share:
            middle = (bottom + top) * 0.5
            return (left, right, bottom, middle - 0.02), (left, right, middle + 0.02, top), 1
        return area, area, self.slots

    def getStockChatArea(self):
        _, area, _ = self._chatAreas(any(message.popup is not None for message in self.messages.values()))
        return area

    def _layout(self, wanted=None):
        if wanted is None:
            wanted = sum(message.popup is not None for message in self.messages.values())
        (left, right, bottom, top), _, capacity = self._chatAreas(wanted > 0)
        slots = max(1, min(wanted, capacity)) if right > left and top - bottom > 0.02 else 0
        bounds = (left, right, top, bottom, slots)
        if self.bounds == bounds:
            return
        self.bounds = bounds
        self.manager.clearCells()
        if not slots:
            return
        height = (top - bottom) / slots
        for index in range(slots):
            row = top - index * height
            self.manager.addCell(left, right, row - height + 0.01, row - 0.01)

    def _remove(self, token):
        message = self.messages.pop(token)
        if message.popup is not None:
            message.popup.unmanage(self.manager)
        nametag = getattr(message.toon, 'nametag', None)
        if nametag is not None:
            nametag.clearBattleChat(token)

    def _removePanel(self):
        if self.panel is not None:
            self.panel.removeNode()
            self.panel = self.manager = self.bounds = None

    def close(self):
        taskMgr.remove(self.taskName)
        for token in list(self.messages):
            self._remove(token)
        self._removePanel()
