import math
from panda3d.core import *
from panda3d.otp import CFSpeech, CFTimeout
from direct.distributed.ClockDelta import globalClockDelta
from direct.distributed.DistributedObject import DistributedObject
from direct.interval import IntervalGlobal as IG
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts
from toontown.suit.Suit import Suit
from toontown.toonbase import TTLocalizer, ToontownGlobals


class DistCogdoCraneCog(Suit, DistributedObject):

    def __init__(self, cr):
        DistributedObject.__init__(self, cr)
        Suit.__init__(self)
        self._moveIval = None
        self._defeatIval = None
        self._flashIval = None
        self._collNodePath = None
        self._entranceId = None
        self._spawnStartT = None
        self._heldByCrane = None
        self.isBoss = False
        self.hp = 1
        self.maxHp = 1
        self.cogState = 'idle'
        self._pendingPath = None
        self._pendingCower = None
        self._pendingGrab = None
        self._pendingRoll = None
        self._pendingBoss = None

    def setGameId(self, gameId):
        self._gameId = gameId

    def getGame(self):
        return self.cr.doId2do.get(self._gameId)

    def canBeGrabbed(self):
        return not self.isBoss and self.cogState in ('walking', 'cowering')

    def setSpawnInfo(self, entranceId, timestamp):
        self._entranceId = entranceId
        self._spawnStartT = globalClockDelta.networkToLocalTime(timestamp)
        if entranceId == GameConsts.BossEntranceId:
            self.isBoss = True

    def announceGenerate(self):
        DistributedObject.announceGenerate(self)
        cn = CollisionNode('craneCog')
        cn.addSolid(CollisionSphere(0, 0, 2.5, 2.5))
        cn.addSolid(CollisionSphere(0, 0, 5.5, 2.3))
        cn.setIntoCollideMask(ToontownGlobals.PieBitmask | ToontownGlobals.CashbotBossObjectBitmask)
        cn.setFromCollideMask(BitMask32(0))
        self._collNodePath = self.attachNewNode(cn)
        self.setTag('craneCogDoId', str(self.doId))
        self.reparentTo(render)

        if self._pendingBoss is not None:
            isBoss, hp, maxHp = self._pendingBoss
            self._pendingBoss = None
            self.setBossMode(isBoss, hp, maxHp)
        if self._pendingPath is not None:
            args = self._pendingPath
            self._pendingPath = None
            self.setPath(*args)
        elif self._pendingCower is not None:
            args = self._pendingCower
            self._pendingCower = None
            self.setCowering(*args)
        elif self._pendingGrab is not None:
            craneId = self._pendingGrab
            self._pendingGrab = None
            self.setGrabbed(craneId)
        elif self._pendingRoll is not None:
            args = self._pendingRoll
            self._pendingRoll = None
            self.setRolling(*args)

    def setPath(self, sx, sy, ex, ey, speed, timestamp):
        if not self.isGenerated():
            self._pendingPath = (sx, sy, ex, ey, speed, timestamp)
            return
        self._detachFromCrane()
        self._stopMoveIval()
        self.cogState = 'boss_charging' if self.isBoss else 'walking'
        if self._collNodePath:
            self._collNodePath.unstash()
        self.reparentTo(render)
        startPos = Point3(sx, sy, GameConsts.FloorZ)
        endPos = Point3(ex, ey, GameConsts.FloorZ)
        dist = (endPos - startPos).length()
        walkDur = dist / max(0.5, speed)
        startT = globalClockDelta.networkToLocalTime(timestamp)
        elapsed = max(0.0, globalClock.getFrameTime() - startT)

        self.setPos(startPos)
        if dist > 0.01:
            self.headsUp(endPos)
        self.loop('walk')
        if dist > 0.01:
            self._moveIval = IG.Sequence(
                IG.LerpPosInterval(self, walkDur, endPos, startPos=startPos),
                IG.Func(self._onPathComplete),
            )
            self._moveIval.start(min(walkDur, elapsed))
        else:
            self._onPathComplete()

    def _onPathComplete(self):
        if self.isBoss:
            self.cogState = 'boss_idle'
            self.setH(180)
            self.loop('neutral')

    def setCowering(self, isCowering, x, y):
        if not self.isGenerated():
            self._pendingCower = (isCowering, x, y)
            return
        if not isCowering:
            return
        self._detachFromCrane()
        self._stopMoveIval()
        self.cogState = 'cowering'
        if self._collNodePath:
            self._collNodePath.unstash()
        self.reparentTo(render)
        self.setPos(x, y, GameConsts.FloorZ)
        self.loop('slip-backward')

    def setGrabbed(self, craneId):
        if not self.isGenerated():
            self._pendingGrab = craneId
            return
        self._stopMoveIval()
        self.cogState = 'grabbed'
        if self._collNodePath:
            self._collNodePath.stash()
        crane = self.cr.doId2do.get(craneId) if self.cr else None
        if crane and crane.gripper:
            self.reparentTo(crane.gripper)
            self.setPosHpr(0, 0, -4.5, 0, 0, 0)
            self.loop('flail')
            crane.attachHeldCog(self)
            self._heldByCrane = crane

    def setRolling(self, sx, sy, ex, ey, timestamp):
        if not self.isGenerated():
            self._pendingRoll = (sx, sy, ex, ey, timestamp)
            return
        self._detachFromCrane()
        self._stopMoveIval()
        self.cogState = 'rolling'
        if self._collNodePath:
            self._collNodePath.stash()
        self.reparentTo(render)
        rollZ = GameConsts.FloorZ + 2.5
        startPos = Point3(sx, sy, rollZ)
        endPos = Point3(ex, ey, rollZ)
        dist = (endPos - startPos).length()
        rollDur = max(0.1, dist / GameConsts.CogRollSpeed)
        startT = globalClockDelta.networkToLocalTime(timestamp)
        elapsed = max(0.0, globalClock.getFrameTime() - startT)

        self.setPos(startPos)
        if dist > 0.01:
            self.headsUp(endPos)
        self.pose('flail', 0)
        spinHpr = self.getHpr() + Vec3(0, 1080 * rollDur, 0)
        self._moveIval = IG.Parallel(
            IG.LerpPosInterval(self, rollDur, endPos, startPos=startPos),
            self.hprInterval(rollDur, spinHpr),
        )
        self._moveIval.start(min(rollDur, elapsed))

    def setBossMode(self, isBoss, hp, maxHp):
        if not self.isGenerated():
            self._pendingBoss = (isBoss, hp, maxHp)
            return
        self.isBoss = bool(isBoss)
        self.hp = hp
        self.maxHp = maxHp
        if self.isBoss:
            self.setScale(1.4)
            if self.cogState == 'idle':
                self.cogState = 'boss_idle'
                self.reparentTo(render)
                self.setPos(*GameConsts.BossIdlePos)
                self.setHpr(180, 0, 0)
                self.loop('neutral')

    def setBossAction(self, actionCode):
        if not self.isGenerated():
            return
        if actionCode == GameConsts.BossActTauntCharge:
            self._say(TTLocalizer.CogdoCraneBossChargeTaunt)
            self.pose('victory', 8)
            sfx = loader.loadSfx('phase_3.5/audio/dial/COG_VO_statement.ogg')
            if sfx:
                base.playSfx(sfx)
        elif actionCode == GameConsts.BossActAttackCrane:
            self._say(TTLocalizer.CogdoCraneBossDisruptTaunt)
            self._playFlash((1.0, 0.8, 0.3, 1.0))
        elif actionCode == GameConsts.BossActHitReact:
            self._playFlash((1.0, 0.25, 0.25, 1.0))
            sfx = loader.loadSfx('phase_5/audio/sfx/AA_drop_safe.ogg')
            if sfx:
                base.playSfx(sfx)
        elif actionCode == GameConsts.BossActAttackAll:
            self._playFlash((1.0, 0.4, 0.1, 1.0))
            sfx = loader.loadSfx('phase_9/audio/sfx/CHQ_FACT_stomper_large.ogg')
            if sfx:
                base.playSfx(sfx)

    def _say(self, text):
        try:
            self.setChatAbsolute(text, CFSpeech | CFTimeout)
        except Exception:
            pass

    def _playFlash(self, color):
        if self._flashIval:
            self._flashIval.finish()
        self._flashIval = IG.Sequence(
            self.colorScaleInterval(0.12, VBase4(*color)),
            self.colorScaleInterval(0.25, VBase4(1.0, 1.0, 1.0, 1.0)),
        )
        self._flashIval.start()

    def setDefeated(self, reason=GameConsts.DefeatExploded):
        self._detachFromCrane()
        self._stopMoveIval()
        self.cogState = 'defeated'
        if self._collNodePath:
            self._collNodePath.stash()
        if self._defeatIval:
            self._defeatIval.finish()
            self._defeatIval = None
        if reason == GameConsts.DefeatZapped:
            sfx = loader.loadSfx('phase_10/audio/sfx/CBHQ_CFO_magnet_on.ogg')
            self._defeatIval = IG.Sequence(
                IG.Parallel(
                    IG.SoundInterval(sfx, node=self),
                    self.colorScaleInterval(0.25, VBase4(0.35, 1.0, 1.0, 1.0)),
                    self.scaleInterval(0.45, Point3(0.01, 0.01, 0.01), blendType='easeIn'),
                ),
                IG.Func(self.hide),
            )
        else:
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

    def _detachFromCrane(self):
        if self._heldByCrane:
            self._heldByCrane.detachHeldCog(self)
            self._heldByCrane = None

    def _stopMoveIval(self):
        if self._moveIval:
            self._moveIval.pause()
            self._moveIval = None

    def disable(self):
        self._detachFromCrane()
        self._stopMoveIval()
        if self._flashIval:
            self._flashIval.finish()
            self._flashIval = None
        if self._defeatIval:
            self._defeatIval.finish()
            self._defeatIval = None
        try:
            self.clearChat()
        except Exception:
            pass
        if self._collNodePath:
            self._collNodePath.removeNode()
            self._collNodePath = None
        DistributedObject.disable(self)

    def delete(self):
        Suit.delete(self)
        DistributedObject.delete(self)

    def setDNAString(self, dnaString):
        Suit.setDNAString(self, dnaString)
