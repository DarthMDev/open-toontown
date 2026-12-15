import time
from collections import deque

from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobal import DistributedObjectGlobal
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

    def trueFriendTalk(self, avId, text):
        """A True Friend's open chat as they typed it: the server sent the other toons nearby the restricted version of the same message."""
        if not hasattr(self, 'fromTrueFriends'):
            self.fromTrueFriends = {}
        self.fromTrueFriends.setdefault(avId, deque(maxlen=8)).append((time.time(), text))

    def takeTrueFriendTalk(self, avId):
        """The typed text that goes with the next open chat message from this toon, or None (not a True Friend's, or nothing was different)."""
        queue = getattr(self, 'fromTrueFriends', {}).get(avId)
        now = time.time()
        while queue:
            when, text = queue.popleft()
            if now - when <= self.TRUE_FRIEND_TEXT_LIFE:
                return text
        return None

    def chatBlocked(self, seconds):
        """The server did not pass a message on: seconds > 0, we are muted for that long; 0, we were sending too fast."""
        la = getattr(base, 'localAvatar', None)
        if la is None:
            return
        if getattr(la, '_talkSentLocal', 0) > 0:
            la._talkSentLocal -= 1               # that message will never come back to be swallowed
        la.setSystemMessage(0, blockedMessage(seconds))
