import time
from collections import deque

from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobal import DistributedObjectGlobal
from otp.otpbase import OTPGlobals
from toontown.chat.ChatFilter import MAX_LENGTH, blockedMessage


class ChatAgent(DistributedObjectGlobal):
    """The client's line to the UberDOG's ChatAgent. Typed chat goes to the server, which filters it and passes it on to the
    toons nearby; a client can no longer broadcast text itself."""
    notify = DirectNotifyGlobal.directNotify.newCategory('ChatAgent')

    def sendChat(self, message, channel=0):
        self.sendUpdate('chatMessage', [message[:MAX_LENGTH], channel])

    def sendChatToTrueFriends(self, restricted, raw):
        """Open chat for the toons nearby (restricted: words not on the word list replaced) plus what was typed for this toon's True Friends."""
        self.sendUpdate('chatMessageToTrueFriends', [restricted[:MAX_LENGTH], raw[:MAX_LENGTH]])

    TRUE_FRIEND_TEXT_LIFE = 5.0          # seconds a True Friend's typed text waits for the message it belongs to
    PENDING_TRUE_FRIEND_LIFE = 1.5       # seconds a restricted setTalk waits for a late trueFriendTalk packet

    @staticmethod
    def _matchesRestricted(typed, shown):
        if not typed or not shown:
            return False
        tWords = typed.split(' ')
        sWords = shown.split(' ')
        if len(tWords) != len(sWords):
            return False
        if (typed.startswith('.') != shown.startswith('.')) and not tWords[0].startswith('\x07'):
            return False
        wl = getattr(base, 'whiteList', None)
        for tw, sw in zip(tWords, sWords):
            if tw == sw:
                continue
            if tw.startswith('\x07') or (len(tw) > 1 and tw[0] == '.' and tw[1] == '\x07'):
                continue
            if wl is not None and not wl.isWord(tw):
                continue
            return False
        return True

    def rememberPendingTrueFriendTalk(self, avId, shown, rendered=None):
        """Remember a recent restricted True Friend setTalk so a late trueFriendTalk packet can upgrade it."""
        if not hasattr(self, 'pendingTrueFriendTalk'):
            self.pendingTrueFriendTalk = {}
        self.pendingTrueFriendTalk.setdefault(avId, deque(maxlen=4)).append((time.time(), shown, rendered))

    def _upgradePendingTrueFriendTalk(self, avId, text):
        pending = getattr(self, 'pendingTrueFriendTalk', {}).get(avId)
        if not pending:
            return False
        now = time.time()
        while pending and now - pending[0][0] > self.PENDING_TRUE_FRIEND_LIFE:
            pending.popleft()
        matchIdx = None
        for idx, (_, shown, _) in enumerate(pending):
            if self._matchesRestricted(text, shown):
                matchIdx = idx
                break
        if matchIdx is None:
            return False
        for _ in range(matchIdx):
            pending.popleft()
        _, _, rendered = pending.popleft()
        cr = getattr(base, 'cr', None)
        if cr is not None and (cr.getFriendFlags(avId) & OTPGlobals.FriendChat):
            toon = cr.doId2do.get(avId)
            if toon is not None:
                newText, _ = toon.scrubTalk(text, [])
                toon.displayTalk(newText, public=False)
                ta = getattr(base, 'talkAssistant', None)
                if ta is not None and rendered is not None:
                    for msg in reversed(getattr(ta, 'historyOpen', ())):
                        if msg.getSenderAvatarId() == avId and msg.getBody() == rendered:
                            msg.setBody(newText)
                            break
        return True

    def trueFriendTalk(self, avId, text):
        """A True Friend's open chat as they typed it: the server sent the other toons nearby the restricted version of the same message."""
        if self._upgradePendingTrueFriendTalk(avId, text):
            return
        if not hasattr(self, 'fromTrueFriends'):
            self.fromTrueFriends = {}
        self.fromTrueFriends.setdefault(avId, deque(maxlen=8)).append((time.time(), text))

    def takeTrueFriendTalk(self, avId, shown=None):
        """The typed text that goes with the next open chat message from this toon, or None (not a True Friend's, or nothing was different)."""
        queue = getattr(self, 'fromTrueFriends', {}).get(avId)
        if not queue:
            return None
        now = time.time()
        while queue and now - queue[0][0] > self.TRUE_FRIEND_TEXT_LIFE:
            queue.popleft()
        if not queue:
            return None
        if shown is None:
            return queue.popleft()[1]
        matchIdx = None
        for idx, (when, text) in enumerate(queue):
            if now - when <= self.TRUE_FRIEND_TEXT_LIFE and self._matchesRestricted(text, shown):
                matchIdx = idx
                break
        if matchIdx is None:
            return None
        for _ in range(matchIdx):
            queue.popleft()
        return queue.popleft()[1]

    def chatBlocked(self, seconds):
        """The server did not pass a message on: seconds > 0, we are muted for that long; 0, we were sending too fast."""
        la = getattr(base, 'localAvatar', None)
        if la is None:
            return
        if getattr(la, '_talkSentLocal', 0) > 0:
            la._talkSentLocal -= 1               # that message will never come back to be swallowed
        la.setSystemMessage(0, blockedMessage(seconds))
