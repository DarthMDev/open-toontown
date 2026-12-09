import traceback

from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobalUD import DistributedObjectGlobalUD
from toontown.chat.ChatFilter import POLICY, blockedMessage


class ChatAgentUD(DistributedObjectGlobalUD):
    """All typed open chat passes through here (as in Toontown Infinite's ChatAgentUD). The sender is the toon the server knows the
    client by, the text is cleaned, bad words are masked, floods are dropped and repeat offenders are muted; then the message is
    published as a setTalk from the sender's own toon, which the zone's toons receive. Clients cannot send setTalk themselves."""
    notify = DirectNotifyGlobal.directNotify.newCategory('ChatAgentUD')

    def chatMessage(self, message, channel):
        avId = self.air.getAvatarIdFromSender()
        if not avId:
            return
        try:
            allowed, text, seconds = POLICY.check(avId, message, 'open')
            if not allowed:
                self.notifyBlocked(avId, seconds)
                return
            dclass = self.air.dclassesByName['DistributedToonUD']
            self.air.send(dclass.aiFormatUpdate('setTalk', avId, avId, self.air.ourChannel, [avId, 0, '', text, [], 0]))
        except Exception:
            self.notify.warning('could not pass on a chat message from %s: %s' % (avId, traceback.format_exc()))

    def notifyBlocked(self, avId, seconds):
        self.sendUpdateToAvatarId(avId, 'chatBlocked', [min(seconds, 65535)])

    def notifyWhisperBlocked(self, avId, seconds):
        # Public chat's chatBlocked also accounts for a pending public echo.
        # Whispers have no public echo; notify only the sending Toon's owner.
        dclass = self.air.dclassesByName['DistributedToonUD']
        channel = self.GetPuppetConnectionChannel(avId)
        self.air.send(dclass.aiFormatUpdate('setSystemMessage', avId, channel, self.air.ourChannel,
                                            [0, blockedMessage(seconds)]))
