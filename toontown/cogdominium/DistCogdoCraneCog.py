from panda3d.core import *
from direct.distributed.ClockDelta import globalClockDelta
from direct.distributed.DistributedObject import DistributedObject
from direct.interval import IntervalGlobal as IG
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts
from toontown.suit.Suit import Suit
from toontown.toonbase import ToontownGlobals

class DistCogdoCraneCog(Suit, DistributedObject):

    def __init__(self, cr):
        DistributedObject.__init__(self, cr)
        Suit.__init__(self)
        self._moveIval = None
        self._defeatIval = None
        self._collNodePath = None
        self._entranceId = None
        self._spawnStartT = None
        return

    def setGameId(self, gameId):
        self._gameId = gameId

    def getGame(self):
        return self.cr.doId2do.get(self._gameId)

    def setSpawnInfo(self, entranceId, timestamp):
        self._entranceId = entranceId
        self._spawnStartT = globalClockDelta.networkToLocalTime(timestamp)
        if self.isGenerated():
            self._startMoveIval(self._entranceId, self._spawnStartT)

    def announceGenerate(self):
        DistributedObject.announceGenerate(self)
        cn = CollisionNode('craneCog')
        cn.addSolid(CollisionSphere(0, 0, 2.2, 2.2))
        cn.addSolid(CollisionSphere(0, 0, 5.2, 2.0))
        cn.setIntoCollideMask(ToontownGlobals.PieBitmask | ToontownGlobals.CashbotBossObjectBitmask)
        cn.setFromCollideMask(BitMask32(0))
        self._collNodePath = self.attachNewNode(cn)
        self.setTag('craneCogDoId', str(self.doId))
        if self._entranceId is not None:
            self._startMoveIval(self._entranceId, self._spawnStartT)

    def _startMoveIval(self, entranceId, startT):
        self._stopMoveIval()
        game = self.getGame()
        if not game:
            return
        unitVecs = (Vec3(1, 0, 0),
         Vec3(0, 1, 0),
         Vec3(-1, 0, 0),
         Vec3(0, -1, 0))
        zOffset = GameConsts.FloorZ - GameConsts.SceneRootPos[2]
        startPos = unitVecs[entranceId] * GameConsts.CogEntranceDistance + Vec3(0, 0, zOffset)
        endPos = unitVecs[entranceId] * GameConsts.CogMachineDistance + Vec3(0, 0, zOffset)
        walkSpeed = GameConsts.getCogWalkSpeed(game.getDifficulty())
        walkDur = (endPos - startPos).length() / max(1.0, walkSpeed)
        sceneRoot = game.getSceneRoot()
        moveIval = IG.Sequence(
            IG.Func(self.reparentTo, sceneRoot),
            IG.Func(self.setPos, startPos),
            IG.Func(self.headsUp, sceneRoot),
            IG.Func(self.loop, 'walk'),
            IG.LerpPosInterval(self, walkDur, endPos, startPos=startPos),
        )
        interactIval = IG.Sequence(
            IG.Func(self.loop, 'neutral'),
            IG.Wait(GameConsts.CogSettings.CogMachineInteractDuration.get()),
        )
        flyIval = IG.Sequence(
            IG.Func(self.pose, 'landing', 0),
            IG.LerpPosInterval(self, GameConsts.CogSettings.CogFlyAwayDuration.get(), self._getFlyAwayDest, blendType='easeIn'),
        )
        self._moveIval = IG.Sequence(moveIval, interactIval, flyIval)
        self._moveIval.start(max(0.0, globalClock.getFrameTime() - startT))

    def setDefeated(self):
        self._stopMoveIval()
        if self._collNodePath:
            self._collNodePath.stash()
        if self._defeatIval:
            self._defeatIval.finish()
            self._defeatIval = None
        sfx = loader.loadSfx('phase_3.5/audio/sfx/ENC_cogfall_apart.ogg')
        self._defeatIval = IG.Sequence(
            IG.Parallel(
                IG.SoundInterval(sfx, node=self),
                self.hprInterval(0.75, self.getHpr() + Vec3(720, 0, 0)),
                self.scaleInterval(0.75, Point3(0.01, 0.01, 0.01), blendType='easeIn'),
            ),
            IG.Func(self.hide),
        )
        self._defeatIval.start()

    def _getFlyAwayDest(self):
        return self.getPos() + Vec3(0, 0, GameConsts.CogSettings.CogFlyAwayHeight.get())

    def _stopMoveIval(self):
        if self._moveIval:
            self._moveIval.finish()
            self._moveIval = None
        self._defeatIval = None
        self._collNodePath = None
        self._entranceId = None
        self._spawnStartT = None
        return

    def disable(self):
        self._stopMoveIval()
        if self._defeatIval:
            self._defeatIval.finish()
            self._defeatIval = None
        if self._collNodePath:
            self._collNodePath.removeNode()
            self._collNodePath = None
        DistributedObject.disable(self)

    def delete(self):
        Suit.delete(self)
        DistributedObject.delete(self)

    def setDNAString(self, dnaString):
        Suit.setDNAString(self, dnaString)
