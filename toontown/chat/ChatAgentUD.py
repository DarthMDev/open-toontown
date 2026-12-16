import traceback

from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobalUD import DistributedObjectGlobalUD
from toontown.chat.ChatFilter import POLICY, blockedMessage, maskBadWords, sanitize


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

    def chatMessageToTrueFriends(self, restricted, raw):
        """Open chat from a toon that has True Friends. `restricted` is what everyone nearby is shown (the client replaced the words that are
        not on the word list); `raw` is what was typed. The raw text goes only to the toon's True Friends that are playing, and their game
        shows it in place of the restricted text of the same message; nobody else is ever sent a word that is not on the list. The rules
        (bad words, floods, mutes) are applied to what was typed."""
        avId = self.air.getAvatarIdFromSender()
        if not avId:
            return
        try:
            allowed, typed, seconds = POLICY.check(avId, raw, 'open')
            if not allowed:
                self.notifyBlocked(avId, seconds)
                return
            shown = maskBadWords(sanitize(restricted))[0]
            presence = getattr(self.air, 'toonPresence', None)
            friends = presence.trueFriendsInSameDistrict(avId) if presence is not None else []
            # only a message that is the same words, with some of them not on the list, is passed on as typed
            sentTrueFriend = bool(friends and typed != shown and len(typed.split(' ')) == len(shown.split(' ')))
            if sentTrueFriend:
                for friendId in friends:
                    self.sendUpdateToAvatarId(friendId, 'trueFriendTalk', [avId, typed])
            if shown:
                dclass = self.air.dclassesByName['DistributedToonUD']
                self.air.send(dclass.aiFormatUpdate('setTalk', avId, avId, self.air.ourChannel,
                                                    [avId, 0, '', shown, [], 1 if sentTrueFriend else 0]))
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
