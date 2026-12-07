from panda3d.core import *
from panda3d.physics import *
from direct.directnotify.DirectNotifyGlobal import directNotify
from direct.task import Task
from toontown.cogdominium.DistCogdoLevelGameAI import DistCogdoLevelGameAI
from toontown.cogdominium.DistCogdoCraneAI import DistCogdoCraneAI
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts
from toontown.cogdominium.CogdoCraneGameBase import CogdoCraneGameBase
from toontown.cogdominium import CogdoGameConsts
from toontown.cogdominium.DistCogdoCraneMoneyBagAI import DistCogdoCraneMoneyBagAI
from toontown.cogdominium.DistCogdoCraneCogAI import DistCogdoCraneCogAI
from toontown.suit.SuitDNA import SuitDNA
import random

class DistCogdoCraneGameAI(CogdoCraneGameBase, DistCogdoLevelGameAI, NodePath):
    notify = directNotify.newCategory('DistCogdoCraneGameAI')

    def __init__(self, air, interior):
        NodePath.__init__(self, uniqueName('CraneGameAI'))
        DistCogdoLevelGameAI.__init__(self, air, interior)
        self._cranes = [None] * CogdoGameConsts.MaxPlayers
        self._moneyBags = [None] * 8
        self._cogs = {}
        self._cogTasks = {}
        self._barrelsLeft = GameConsts.TotalBarrels
        self._cogsDefeated = 0
        self._cogTarget = 8
        self._doorOpen = False
        self.memoCount = 0
        self._spawnTaskName = None
        self._gameDoneEvent = None
        self._finishDoneEvent = None

    def delete(self):
        self._cleanupGameTasks()
        self._cleanupCogs()
        DistCogdoLevelGameAI.delete(self)
        self.removeNode()

    def isDoorOpen(self):
        return True

    def isToonInDoor(self, toonId):
        return self._doorOpen

    def getGameState(self):
        return (self._barrelsLeft, self._cogsDefeated, self._cogTarget)

    def d_setGameState(self):
        self.sendUpdate('setGameState', [self._barrelsLeft, self._cogsDefeated, self._cogTarget])

    def getDroneCogDNA(self):
        dna = SuitDNA()
        if random.random() < 0.25:
            dna.newSuit('mb')
        else:
            dna.newSuitRandom(level=random.randint(1, 6), dept='m')
        return dna

    def enterLoaded(self):
        DistCogdoLevelGameAI.enterLoaded(self)
        self.scene = NodePath('scene')
        cn = CollisionNode('walls')
        cs = CollisionSphere(0, 0, 0, 13)
        cn.addSolid(cs)
        cs = CollisionInvSphere(0, 0, 0, 42)
        cn.addSolid(cs)
        self.attachNewNode(cn)
        for i in range(CogdoGameConsts.MaxPlayers):
            crane = DistCogdoCraneAI(self.air, self, i)
            crane.generateWithRequired(self.zoneId)
            self._cranes[i] = crane

        for i in range(len(self._moneyBags)):
            mBag = DistCogdoCraneMoneyBagAI(self.air, self, i)
            mBag.generateWithRequired(self.zoneId)
            self._moneyBags[i] = mBag

    def exitLoaded(self):
        self._cleanupGameTasks()
        self._cleanupCogs()
        for i in range(len(self._moneyBags)):
            if self._moneyBags[i]:
                self._moneyBags[i].requestDelete()
                self._moneyBags[i] = None

        for i in range(CogdoGameConsts.MaxPlayers):
            if self._cranes[i]:
                self._cranes[i].requestDelete()
                self._cranes[i] = None

        DistCogdoLevelGameAI.exitLoaded(self)

    def enterGame(self):
        DistCogdoLevelGameAI.enterGame(self)
        numPlayers = max(1, self.getNumPlayers())
        diff = self.getDifficulty()
        self._barrelsLeft = GameConsts.TotalBarrels
        self._cogsDefeated = 0
        self._cogTarget = GameConsts.getCogTarget(diff, numPlayers)
        self._doorOpen = False
        self.memoCount = 0
        self.d_setGameState()

        for i in range(self.getNumPlayers()):
            self._cranes[i].request('Controlled', self.getToonIds()[i])

        for i in range(len(self._moneyBags)):
            if self._moneyBags[i]:
                self._moneyBags[i].request('Initial')

        self._spawnTaskName = self.uniqueName('craneCogSpawn')
        taskMgr.doMethodLater(1.5, self._spawnCogTask, self._spawnTaskName)
        self._scheduleGameDone()

    def _spawnCogTask(self, task):
        if not self.fsm or self.fsm.getCurrentState().getName() != 'Game':
            return Task.done
        numPlayers = max(1, self.getNumPlayers())
        diff = self.getDifficulty()
        maxActive = GameConsts.getMaxActiveCogs(diff, numPlayers)
        activeCogs = [c for c in self._cogs.values() if not c.defeated and not c.triggeredMachine]
        if len(activeCogs) < maxActive:
            self._spawnOneCog()
        period = GameConsts.getCogSpawnPeriod(diff, numPlayers)
        task.delayTime = period
        return Task.again

    def _spawnOneCog(self):
        usedEntrances = {c.getEntranceId() for c in self._cogs.values() if not c.defeated and not c.triggeredMachine}
        available = [i for i in range(4) if i not in usedEntrances]
        entranceId = random.choice(available if available else list(range(4)))
        cog = DistCogdoCraneCogAI(self.air, self, self.getDroneCogDNA(), entranceId, globalClock.getFrameTime())
        cog.generateWithRequired(self.zoneId)
        cogId = cog.doId
        self._cogs[cogId] = cog

        walkDist = GameConsts.CogEntranceDistance - GameConsts.CogMachineDistance
        walkSpeed = GameConsts.getCogWalkSpeed(self.getDifficulty())
        walkDur = walkDist / max(1.0, walkSpeed)
        interactDur = GameConsts.CogSettings.CogMachineInteractDuration.get()
        tName = self.uniqueName('cogMachine-%s' % cogId)
        self._cogTasks[cogId] = tName
        taskMgr.doMethodLater(walkDur + interactDur, self._handleCogReachedMachine, tName, extraArgs=[cogId])

    def _handleCogReachedMachine(self, cogId, task=None):
        self._cogTasks.pop(cogId, None)
        if not self.fsm or self.fsm.getCurrentState().getName() != 'Game':
            return Task.done
        cog = self._cogs.get(cogId)
        if not cog or cog.defeated or cog.triggeredMachine:
            return Task.done

        cog.triggeredMachine = True
        self._barrelsLeft = max(0, self._barrelsLeft - 1)
        self.d_setGameState()

        flyDur = GameConsts.CogSettings.CogFlyAwayDuration.get()
        tName = self.uniqueName('cogDespawn-%s' % cogId)
        self._cogTasks[cogId] = tName
        taskMgr.doMethodLater(flyDur, self._despawnCogTask, tName, extraArgs=[cogId])

        if self._barrelsLeft <= 0:
            self._doorOpen = False
            self._handleGameFinished()
        return Task.done

    def _despawnCogTask(self, cogId, task=None):
        self._cogTasks.pop(cogId, None)
        cog = self._cogs.pop(cogId, None)
        if cog and not cog.isDeleted():
            cog.requestDelete()
        return Task.done

    def requestHitCog(self, cogId, bagId):
        avId = self.air.getAvatarIdFromSender()
        if not self._validateSenderId(avId):
            return
        if not self.fsm or self.fsm.getCurrentState().getName() != 'Game':
            return

        cog = self._cogs.get(cogId)
        if not cog or cog.defeated or cog.triggeredMachine:
            return

        bag = self.air.doId2do.get(bagId)
        if bag not in self._moneyBags:
            return
        if bag.state not in ('Dropped', 'SlidingFloor', 'Grabbed'):
            return

        tName = self._cogTasks.pop(cogId, None)
        if tName:
            taskMgr.remove(tName)

        cog.defeated = True
        cog.d_setDefeated()

        tName = self.uniqueName('cogDefeatDespawn-%s' % cogId)
        self._cogTasks[cogId] = tName
        taskMgr.doMethodLater(1.5, self._despawnCogTask, tName, extraArgs=[cogId])

        self._cogsDefeated += 1
        self.memoCount = self._cogsDefeated
        self.d_setGameState()

        if self._cogsDefeated >= self._cogTarget:
            self._doorOpen = True
            self._handleGameFinished()

    def _scheduleGameDone(self):
        timeLeft = GameConsts.Settings.GameDuration.get() - (globalClock.getRealTime() - self.getStartTime())
        if timeLeft > 0:
            self._gameDoneEvent = self.uniqueName('craneGameDone')
            taskMgr.doMethodLater(timeLeft, self._gameDoneDL, self._gameDoneEvent)
        else:
            self._gameDoneDL()

    def _cleanupGameTasks(self):
        if self._spawnTaskName:
            taskMgr.remove(self._spawnTaskName)
            self._spawnTaskName = None
        if self._gameDoneEvent:
            taskMgr.remove(self._gameDoneEvent)
            self._gameDoneEvent = None
        if self._finishDoneEvent:
            taskMgr.remove(self._finishDoneEvent)
            self._finishDoneEvent = None
        for tName in list(self._cogTasks.values()):
            taskMgr.remove(tName)
        self._cogTasks.clear()

    def _cleanupCogs(self):
        for cog in list(self._cogs.values()):
            if cog and not cog.isDeleted():
                cog.requestDelete()
        self._cogs.clear()

    def exitGame(self):
        self._cleanupGameTasks()
        self._cleanupCogs()
        for crane in self._cranes:
            if crane and not crane.isDeleted() and crane.state == 'Controlled':
                crane.request('Free')

    def _gameDoneDL(self, task=None):
        self._gameDoneEvent = None
        self._doorOpen = self._barrelsLeft > 0
        self._handleGameFinished()
        return Task.done if task else None

    def handleToonDisconnected(self, toonId):
        DistCogdoLevelGameAI.handleToonDisconnected(self, toonId)
        self._releaseToonCrane(toonId)

    def handleToonWentSad(self, toonId):
        DistCogdoLevelGameAI.handleToonWentSad(self, toonId)
        self._releaseToonCrane(toonId)

    def _releaseToonCrane(self, toonId):
        for crane in self._cranes:
            if crane and not crane.isDeleted() and crane.avId == toonId and crane.state == 'Controlled':
                crane.request('Free')

    def forceWin(self):
        self._doorOpen = True
        self._cogsDefeated = max(self._cogsDefeated, self._cogTarget)
        self.memoCount = self._cogsDefeated
        self.d_setGameState()
        self._handleGameFinished(overrideEndless=True)

    def _handleGameEnd(self):
        self._doorOpen = True
        self._cogsDefeated = max(self._cogsDefeated, self._cogTarget)
        self.memoCount = self._cogsDefeated
        self.d_setGameState()
        DistCogdoLevelGameAI._handleGameEnd(self)

    def enterFinish(self):
        DistCogdoLevelGameAI.enterFinish(self)
        score = (self._barrelsLeft / float(GameConsts.TotalBarrels)) if self._doorOpen else 0.0
        self.setScore(score)
        self._finishDoneEvent = self.uniqueName('craneFinishDone')
        taskMgr.doMethodLater(GameConsts.FinishDuration, self._finishDoneDL, self._finishDoneEvent)

    def exitFinish(self):
        if self._finishDoneEvent:
            taskMgr.remove(self._finishDoneEvent)
            self._finishDoneEvent = None

    def _finishDoneDL(self, task):
        self._finishDoneEvent = None
        self.announceGameDone()
        return Task.done

    if __dev__:

        def _handleGameDurationChanged(self, gameDuration):
            if self._gameDoneEvent is not None:
                taskMgr.remove(self._gameDoneEvent)
                self._gameDoneEvent = None
                self._scheduleGameDone()
