from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobal import DistributedObjectGlobal
from toontown.chat.ChatFilter import MAX_LENGTH, blockedMessage


class ChatAgent(DistributedObjectGlobal):
    """The client's line to the UberDOG's ChatAgent. Typed chat goes to the server, which filters it and passes it on to the
    toons nearby; a client can no longer broadcast text itself."""
    notify = DirectNotifyGlobal.directNotify.newCategory('ChatAgent')

    def sendChat(self, message, channel=0):
        self.sendUpdate('chatMessage', [message[:MAX_LENGTH], channel])

    def chatBlocked(self, seconds):
        """The server did not pass a message on: seconds > 0, we are muted for that long; 0, we were sending too fast."""
        la = getattr(base, 'localAvatar', None)
        if la is None:
            return
        if getattr(la, '_talkSentLocal', 0) > 0:
            la._talkSentLocal -= 1               # that message will never come back to be swallowed
        la.setSystemMessage(0, blockedMessage(seconds))
