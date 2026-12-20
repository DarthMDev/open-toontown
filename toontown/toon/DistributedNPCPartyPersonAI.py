from .DistributedNPCToonBaseAI import DistributedNPCToonBaseAI
from toontown.toonbase import TTLocalizer
from direct.task import Task
from toontown.toonbase import ToontownGlobals
from toontown.toon import NPCToons
from direct.distributed import ClockDelta
from toontown.parties import PartyGlobals

class DistributedNPCPartyPersonAI(DistributedNPCToonBaseAI):

    def __init__(self, air, npcId):
        DistributedNPCToonBaseAI.__init__(self, air, npcId)
        self.givesQuests = 0
        self.busy = []

    def delete(self):
        taskMgr.remove(self.uniqueName('clearMovie'))
        self.ignoreAll()
        DistributedNPCToonBaseAI.delete(self)

    def avatarEnter(self):
        avId = self.air.getAvatarIdFromSender()
        if avId not in self.air.doId2do:
            self.notify.warning('Avatar: %s not found' % avId)
            return
        if self.isBusy(avId):
            self.freeAvatar(avId)
            return
        av = self.air.doId2do[avId]
        if avId not in self.busy:
            self.busy.append(avId)
        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])
        parties = av.hostedParties
        if not self.air.partyManager.canBuyParties():
            flag = NPCToons.PARTY_MOVIE_COMINGSOON
            self.d_setMovie(avId, flag)
            self.sendClearMovie(avId)
        elif av.getTotalMoney() < PartyGlobals.MinimumPartyCost:
            flag = NPCToons.PARTY_MOVIE_MINCOST
            self.d_setMovie(avId, flag)
            self.sendClearMovie(avId)
        elif av.canPlanParty():
            flag = NPCToons.PARTY_MOVIE_START
            self.d_setMovie(avId, flag)
            self.scheduleMovieTimeout(avId, 30.0, self.sendTimeoutMovie)
        else:
            flag = NPCToons.PARTY_MOVIE_ALREADYHOSTING
            self.d_setMovie(avId, flag)
            self.sendClearMovie(avId)
        DistributedNPCToonBaseAI.avatarEnter(self)
        return

    def rejectAvatar(self, avId):
        self.notify.warning('rejectAvatar: should not be called by a party person!')

    def d_setMovie(self, avId, flag, extraArgs = []):
        self.sendUpdateToAvatarId(avId, 'setMovie', [flag,
         self.npcId,
         avId,
         extraArgs,
         ClockDelta.globalClockDelta.getRealNetworkTime()])

    def sendTimeoutMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.d_setMovie(avId, NPCToons.PARTY_MOVIE_TIMEOUT)
        self.sendClearMovie(avId)
        return Task.done

    def sendClearMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.cancelMovieTimeout(avId)
        self.ignore(self.air.getAvatarExitEvent(avId))
        self.busy.remove(avId)
        self.d_setMovie(avId, NPCToons.PARTY_MOVIE_CLEAR)
        return Task.done

    def answer(self, wantsToPlan):
        avId = self.air.getAvatarIdFromSender()
        if avId not in self.busy:
            self.air.writeServerEvent('suspicious', avId, 'DistributedNPCPartyPersonAI.answer busy with %s' % self.busy)
            self.notify.warning('somebody called setMovieDone that I was not busy with! avId: %s' % avId)
            return
        if wantsToPlan:
            av = self.air.doId2do.get(avId)
            if av:
                if av.getGameAccess() != ToontownGlobals.AccessFull:
                    self.air.writeServerEvent('suspicious', avId, 'DistributedNPCPartyPersonAI.free player tried to host party.')
                    flag = NPCToons.PARTY_MOVIE_ONLYPAID
                    self.d_setMovie(avId, flag)
                else:
                    zoneId = self.air.allocateZone()
                    hoodId = ToontownGlobals.PartyHood
                    self.d_setMovie(avId, NPCToons.PARTY_MOVIE_COMPLETE, [hoodId, zoneId])
        else:
            av = self.air.doId2do.get(avId)
            if av:
                self.d_setMovie(avId, NPCToons.PARTY_MOVIE_MAYBENEXTTIME)
        self.sendClearMovie(avId)
        return

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
        self.notify.warning('not busy with avId: %s, busy: %s ' % (avId, self.busy))
        self.cancelMovieTimeout(avId)
        self.sendClearMovie(avId)
        return
