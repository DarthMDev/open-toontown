from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobal import DistributedObjectGlobal


class ChatAgent(DistributedObjectGlobal):
    """The client's line to the UberDOG's ChatAgent. Typed chat goes to the server, which filters it and passes it on to the
    toons nearby; a client can no longer broadcast text itself."""
    notify = DirectNotifyGlobal.directNotify.newCategory('ChatAgent')

    def sendChat(self, message, channel=0):
        self.sendUpdate('chatMessage', [message[:256], channel])

    def chatBlocked(self, seconds):
        """The server did not pass a message on: seconds > 0, we are muted for that long; 0, we were sending too fast."""
        la = getattr(base, 'localAvatar', None)
        if la is None:
            return
        if getattr(la, '_talkSentLocal', 0) > 0:
            la._talkSentLocal -= 1               # that message will never come back to be swallowed
        if seconds > 0:
            minutes = max(1, (seconds + 59) // 60)
            text = 'You have been muted for %d minute%s for using words that are not allowed.' % (minutes, '' if minutes == 1 else 's')
        else:
            text = 'Slow down! You are chatting too fast.'
        la.setSystemMessage(0, text)
