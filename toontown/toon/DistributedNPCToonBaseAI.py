from otp.ai.AIBaseGlobal import *
from panda3d.core import *
from . import DistributedToonAI
from direct.fsm import ClassicFSM
from direct.fsm import State
from direct.distributed import ClockDelta
from toontown.toonbase import ToontownGlobals
from . import NPCToons
from direct.task import Task
from toontown.quest import Quests

class DistributedNPCToonBaseAI(DistributedToonAI.DistributedToonAI):

    def __init__(self, air, npcId, questCallback = None):
        DistributedToonAI.DistributedToonAI.__init__(self, air)
        self.air = air
        self.npcId = npcId
        self.busy = []
        self.questCallback = questCallback
        self.givesQuests = 1

    def delete(self):
        taskMgr.remove(self.uniqueName('clearMovie'))
        for avId in list(self.busy):
            self.cancelMovieTimeout(avId)
        self.ignoreAll()
        DistributedToonAI.DistributedToonAI.delete(self)

    def _doPlayerEnter(self):
        pass

    def _doPlayerExit(self):
        pass

    def _announceArrival(self):
        pass

    def isPlayerControlled(self):
        return False

    def getHq(self):
        return 0

    def getTailor(self):
        return 0

    def getGivesQuests(self):
        return self.givesQuests

    def avatarEnter(self):
        pass

    def movieTaskName(self, avId):
        return self.uniqueName('clearMovie-%s' % avId)

    def cancelMovieTimeout(self, avId):
        taskMgr.remove(self.movieTaskName(avId))

    def scheduleMovieTimeout(self, avId, delay, callback):
        self.cancelMovieTimeout(avId)
        taskMgr.doMethodLater(delay, callback, self.movieTaskName(avId),
                              extraArgs=[avId], appendTask=True)

    def isBusy(self, avId):
        return avId in self.busy

    def getNpcId(self):
        return self.npcId

    def freeAvatar(self, avId):
        self.sendUpdateToAvatarId(avId, 'freeAvatar', [])

    def setPositionIndex(self, posIndex):
        self.posIndex = posIndex

    def getPositionIndex(self):
        return self.posIndex
