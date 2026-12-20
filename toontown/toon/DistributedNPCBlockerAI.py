from otp.ai.AIBaseGlobal import *
from panda3d.core import *
from .DistributedNPCToonBaseAI import *
from . import NPCToons
from direct.task.Task import Task

class DistributedNPCBlockerAI(DistributedNPCToonBaseAI):

    def __init__(self, air, npcId):
        DistributedNPCToonBaseAI.__init__(self, air, npcId)
        self.tutorial = 0

    def delete(self):
        taskMgr.remove(self.uniqueName('clearMovie'))
        self.ignoreAll()
        DistributedNPCToonBaseAI.delete(self)

    def setTutorial(self, val):
        self.tutorial = val

    def getTutorial(self):
        return self.tutorial

    def avatarEnter(self):
        avId = self.air.getAvatarIdFromSender()
        DistributedNPCToonBaseAI.avatarEnter(self)
        av = self.air.doId2do.get(avId)
        if av is None:
            self.notify.warning('toon isnt there! toon: %s' % avId)
            return
        if self.isBusy(avId):
            return
        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])
        self.sendStartMovie(avId)
        return

    def sendStartMovie(self, avId):
        if avId not in self.busy:
            self.busy.append(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.BLOCKER_MOVIE_START,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, NPCToons.CLERK_COUNTDOWN_TIME, self.sendTimeoutMovie)

    def sendTimeoutMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.BLOCKER_MOVIE_TIMEOUT,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(avId)
        return Task.done

    def sendClearMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.cancelMovieTimeout(avId)
        self.ignore(self.air.getAvatarExitEvent(avId))
        self.busy.remove(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.BLOCKER_MOVIE_CLEAR,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        return Task.done

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
        if not self.tutorial:
            self.sendTimeoutMovie(avId)
        return
