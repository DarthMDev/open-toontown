import math
import random
from panda3d.core import *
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


class DistCogdoCraneGameAI(CogdoCraneGameBase, DistCogdoLevelGameAI, NodePath):
    notify = directNotify.newCategory('DistCogdoCraneGameAI')

    def __init__(self, air, interior):
        NodePath.__init__(self, uniqueName('CraneGameAI'))
        DistCogdoLevelGameAI.__init__(self, air, interior)
        self._cranes = [None] * CogdoGameConsts.MaxPlayers
        self._moneyBags = [None] * 8
        self._cogs = {}
        self._cogTasks = {}
        self._rollTasks = {}
        self._bossCog = None
        self._bossState = GameConsts.BossNone

        self._laffBank = 0
        self._cogsDefeated = 0
        self._bestCombo = 0
        self._waveNum = 0
        self._waveRemaining = 0
        self._phase = GameConsts.PhaseActive
        self.memoCount = 0

        self._spawnTaskName = None
        self._bossDisruptTaskName = None
        self._bossChargeTaskName = None
        self._bossRespawnTaskName = None
        self._bossMoveTaskName = None
        self._overtimeSafetyTaskName = None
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
        return True

    def getCraneGameState(self):
        return (self._laffBank, self._cogsDefeated, self._bestCombo, self._waveNum, self._phase)

    def d_setCraneGameState(self):
        self.sendUpdate('setCraneGameState', [
            min(65535, self._laffBank),
            min(65535, self._cogsDefeated),
            min(255, self._bestCombo),
            min(255, self._waveNum),
            self._phase,
        ])

    def getBossStatus(self):
        bossId = self._bossCog.doId if self._bossCog and not self._bossCog.isDeleted() else 0
        hp = self._bossCog.hp if self._bossCog else 0
        maxHp = self._bossCog.maxHp if self._bossCog else 0
        return (bossId, hp, maxHp, self._bossState)

    def d_setBossStatus(self):
        self.sendUpdate('setBossStatus', list(self.getBossStatus()))

    def getDroneCogDNA(self):
        dna = SuitDNA()
        dna.newSuitRandom(level=random.randint(1, 6), dept='m')
        return dna

    def getBossCogDNA(self):
        dna = SuitDNA()
        dna.newSuit('mb')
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
        self._laffBank = 0
        self._cogsDefeated = 0
        self._bestCombo = 0
        self._waveNum = 0
        self._waveRemaining = 0
        self._phase = GameConsts.PhaseActive
        self.memoCount = 0
        self.d_setCraneGameState()

        for i in range(self.getNumPlayers()):
            self._cranes[i].request('Controlled', self.getToonIds()[i])

        for bag in self._moneyBags:
            if bag:
                bag.request('Initial')

        self._spawnBossCog()
        self._spawnTaskName = self.uniqueName('craneWaveStart')
        taskMgr.doMethodLater(1.5, self._startNextWave, self._spawnTaskName)
        self._scheduleBossDisrupt()
        self._scheduleBossCharge()
        self._scheduleGameDone()

    def _isGameRunning(self):
        return bool(self.fsm and self.fsm.getCurrentState().getName() == 'Game')

    def _getControlledCranes(self):
        return [
            crane for crane in self._cranes
            if crane and not crane.isDeleted() and crane.state == 'Controlled' and crane.avId
        ]

    def _getCraneTargetXY(self, craneIndex):
        cx, cy, _, h, _, _ = GameConsts.CranePosHprs[craneIndex]
        rad = math.radians(h)
        # Controls sit at local (0, -4.9, 0), front edge slightly forward toward arena
        tx = cx + math.sin(rad) * 4.9
        ty = cy - math.cos(rad) * 4.9
        return (tx, ty)

    def _activeMinions(self):
        return [
            c for c in self._cogs.values()
            if c and not c.isBoss and not c.defeated and not c.isDeleted()
        ]

    def _spawnBossCog(self, task=None):
        self._bossRespawnTaskName = None
        if not self._isGameRunning() or self._phase != GameConsts.PhaseActive:
            return Task.done
        if self._bossCog and not self._bossCog.isDeleted():
            return Task.done
        numPlayers = max(1, self.getNumPlayers())
        maxHp = GameConsts.getBossMaxHp(self.getDifficulty(), numPlayers)
        boss = DistCogdoCraneCogAI(
            self.air, self, self.getBossCogDNA(), GameConsts.BossEntranceId, globalClock.getFrameTime(), maxHp=maxHp
        )
        boss.generateWithRequired(self.zoneId)
        boss.d_setBossMode(True, maxHp, maxHp)
        self._bossCog = boss
        self._bossState = GameConsts.BossIdle
        self.d_setBossStatus()
        return Task.done

    def _startNextWave(self, task=None):
        self._spawnTaskName = None
        if not self._isGameRunning() or self._phase != GameConsts.PhaseActive:
            return Task.done
        numPlayers = max(1, self.getNumPlayers())
        diff = self.getDifficulty()
        self._waveNum += 1
        self._waveRemaining = GameConsts.getWaveSize(diff, numPlayers, self._waveNum)
        self.d_setCraneGameState()
        self._spawnTaskName = self.uniqueName('craneWaveTick')
        taskMgr.doMethodLater(0.5, self._spawnWaveCogTask, self._spawnTaskName)
        return Task.done

    def _spawnWaveCogTask(self, task):
        if not self._isGameRunning() or self._phase != GameConsts.PhaseActive:
            self._spawnTaskName = None
            return Task.done
        if self._bossState == GameConsts.BossCharging:
            task.delayTime = 1.0
            return Task.again

        numPlayers = max(1, self.getNumPlayers())
        diff = self.getDifficulty()
        if self._waveRemaining > 0:
            maxActive = GameConsts.getMaxActiveMinions(diff, numPlayers)
            if len(self._activeMinions()) < maxActive:
                self._spawnMinionCog()
                self._waveRemaining -= 1
            task.delayTime = GameConsts.getWaveSpawnInterval(diff, numPlayers)
            return Task.again

        self._spawnTaskName = self.uniqueName('craneWavePause')
        taskMgr.doMethodLater(GameConsts.getWavePause(diff), self._startNextWave, self._spawnTaskName)
        return Task.done

    def _spawnMinionCog(self):
        controlled = self._getControlledCranes()
        if controlled:
            targetCrane = random.choice(controlled)
            craneIndex = targetCrane.index
        else:
            craneIndex = 0
        tx, ty = self._getCraneTargetXY(craneIndex)
        sx = GameConsts.BackDoorPos[0] + random.uniform(-7.0, 7.0)
        sy = GameConsts.BackDoorPos[1]
        now = globalClock.getFrameTime()
        entranceId = random.randrange(4)
        cog = DistCogdoCraneCogAI(self.air, self, self.getDroneCogDNA(), entranceId, now)
        cog.targetCraneIndex = craneIndex
        cog.generateWithRequired(self.zoneId)
        cogId = cog.doId
        self._cogs[cogId] = cog

        speed = GameConsts.getCogWalkSpeed(self.getDifficulty())
        walkDur = cog.setPathState('walking', sx, sy, tx, ty, speed, now)
        self._scheduleMinionArrival(cogId, walkDur)

    def _scheduleMinionArrival(self, cogId, walkDur):
        old = self._cogTasks.pop(cogId, None)
        if old:
            taskMgr.remove(old)
        tName = self.uniqueName('cogReachCrane-%s' % cogId)
        self._cogTasks[cogId] = tName
        taskMgr.doMethodLater(max(0.1, walkDur), self._handleCogReachedCrane, tName, extraArgs=[cogId])

    def _handleCogReachedCrane(self, cogId, task=None):
        self._cogTasks.pop(cogId, None)
        if not self._isGameRunning():
            return Task.done
        cog = self._cogs.get(cogId)
        if not cog or cog.defeated or cog.cogState != 'walking':
            return Task.done

        crane = self._cranes[cog.targetCraneIndex] if cog.targetCraneIndex < len(self._cranes) else None
        toonId = crane.avId if crane and crane.state == 'Controlled' else 0
        if toonId:
            av = self.air.doId2do.get(toonId)
            if av and av.getHp() > 0:
                dmg = GameConsts.getMinionDamage(self.getDifficulty())
                av.takeDamage(dmg, quietly=0)
        self.sendUpdate('announceZap', [cog.targetCraneIndex, toonId])
        self._defeatMinion(cog, GameConsts.DefeatZapped, countScore=False, despawnDelay=1.0)
        self._checkOvertimeComplete()
        return Task.done

    def _defeatMinion(self, cog, reason, countScore=True, despawnDelay=1.4):
        cogId = cog.doId
        tName = self._cogTasks.pop(cogId, None)
        if tName:
            taskMgr.remove(tName)
        rName = self._rollTasks.pop(cogId, None)
        if rName:
            taskMgr.remove(rName)
        cog.defeated = True
        cog.cogState = 'defeated'
        cog.d_setDefeated(reason)
        if countScore:
            self._cogsDefeated += 1
        dName = self.uniqueName('cogDespawn-%s' % cogId)
        self._cogTasks[cogId] = dName
        taskMgr.doMethodLater(despawnDelay, self._despawnCogTask, dName, extraArgs=[cogId])

    def _despawnCogTask(self, cogId, task=None):
        self._cogTasks.pop(cogId, None)
        cog = self._cogs.pop(cogId, None)
        if cog and not cog.isDeleted():
            cog.requestDelete()
        return Task.done

    def requestBagExplode(self, bagId, x, y, z):
        avId = self.air.getAvatarIdFromSender()
        if not self._validateSenderId(avId) or not self._isGameRunning():
            return
        bag = self.air.doId2do.get(bagId)
        if bag not in self._moneyBags:
            return
        if bag.state not in ('Dropped', 'Grabbed', 'SlidingFloor'):
            return

        x = max(GameConsts.ArenaMinX, min(GameConsts.ArenaMaxX, x))
        y = max(GameConsts.ArenaMinY, min(GameConsts.ArenaMaxY, y))
        bag.triggerExploded()
        self.sendUpdate('bagExploded', [bagId, x, y, GameConsts.FloorZ])

        now = globalClock.getFrameTime()
        hitCogs = []
        r2 = GameConsts.MoneyBagAoeRadius * GameConsts.MoneyBagAoeRadius
        for cog in list(self._activeMinions()):
            if cog.cogState not in ('walking', 'cowering'):
                continue
            pos = cog.getCurrentPos(now)
            if not pos:
                continue
            dx = pos[0] - x
            dy = pos[1] - y
            if dx * dx + dy * dy <= r2:
                hitCogs.append(cog)

        for cog in hitCogs:
            self._defeatMinion(cog, GameConsts.DefeatExploded, countScore=True)

        laffGain = GameConsts.computeComboLaff(len(hitCogs))
        if laffGain > 0:
            self._laffBank += laffGain
            self.memoCount = self._laffBank
            self._bestCombo = max(self._bestCombo, len(hitCogs))
            self.sendUpdate('announceCombo', [min(255, len(hitCogs)), min(255, laffGain), x, y])

        if self._bossCog and not self._bossCog.defeated and self._bossState in (GameConsts.BossIdle, GameConsts.BossCharging):
            bPos = self._bossCog.getCurrentPos(now)
            if bPos:
                br = GameConsts.MoneyBagAoeRadius + 2.0
                if (bPos[0] - x) ** 2 + (bPos[1] - y) ** 2 <= br * br:
                    self._damageBoss(1, x, y)

        self.d_setCraneGameState()
        self._checkOvertimeComplete()

    def requestGrabCog(self, cogId):
        avId = self.air.getAvatarIdFromSender()
        if not self._validateSenderId(avId) or not self._isGameRunning():
            return
        crane = self._findCraneForAvatar(avId)
        if not crane or crane.objectId != 0 or crane.grabbedCogId != 0:
            return
        cog = self._cogs.get(cogId)
        if not cog or cog.isBoss or cog.defeated or cog.cogState not in ('walking', 'cowering'):
            return

        tName = self._cogTasks.pop(cogId, None)
        if tName:
            taskMgr.remove(tName)
        cog.cogState = 'grabbed'
        cog.grabbedByCraneId = crane.doId
        crane.grabbedCogId = cogId
        cog.d_setGrabbed(crane.doId)

    def requestThrowCog(self, cogId, sx, sy, dirX, dirY):
        avId = self.air.getAvatarIdFromSender()
        if not self._validateSenderId(avId) or not self._isGameRunning():
            return
        crane = self._findCraneForAvatar(avId)
        if not crane or crane.grabbedCogId != cogId:
            return
        cog = self._cogs.get(cogId)
        crane.grabbedCogId = 0
        if not cog or cog.defeated:
            return

        cog.grabbedByCraneId = 0
        sx = max(GameConsts.ArenaMinX + 1.0, min(GameConsts.ArenaMaxX - 1.0, sx))
        sy = max(GameConsts.ArenaMinY + 1.0, min(GameConsts.ArenaMaxY - 1.0, sy))
        mag = math.hypot(dirX, dirY)
        if mag < 0.05:
            dirX, dirY = 0.0, 1.0
        else:
            dirX, dirY = dirX / mag, dirY / mag

        ex, ey = self._rayToArenaWall(sx, sy, dirX, dirY)
        now = globalClock.getFrameTime()
        rollDur = cog.setRollState(sx, sy, ex, ey, now)

        rName = self.uniqueName('cogRollTick-%s' % cogId)
        self._rollTasks[cogId] = rName
        taskMgr.doMethodLater(0.05, self._tickRollingCog, rName,
                              extraArgs=[cogId, rollDur], appendTask=True)

    @staticmethod
    def _rayToArenaWall(sx, sy, dx, dy):
        ts = []
        if dx > 1e-4:
            ts.append((GameConsts.ArenaMaxX - sx) / dx)
        elif dx < -1e-4:
            ts.append((GameConsts.ArenaMinX - sx) / dx)
        if dy > 1e-4:
            ts.append((GameConsts.ArenaMaxY - sy) / dy)
        elif dy < -1e-4:
            ts.append((GameConsts.ArenaMinY - sy) / dy)
        positive = [t for t in ts if t > 0.0]
        tMin = min(positive) if positive else 1.0
        ex = max(GameConsts.ArenaMinX, min(GameConsts.ArenaMaxX, sx + dx * tMin))
        ey = max(GameConsts.ArenaMinY, min(GameConsts.ArenaMaxY, sy + dy * tMin))
        return (ex, ey)

    def _tickRollingCog(self, cogId, rollDur, task):
        if not self._isGameRunning():
            self._rollTasks.pop(cogId, None)
            return Task.done
        cog = self._cogs.get(cogId)
        if not cog or cog.defeated or cog.cogState != 'rolling':
            self._rollTasks.pop(cogId, None)
            return Task.done

        now = globalClock.getFrameTime()
        pos = cog.getCurrentPos(now)
        if not pos:
            self._rollTasks.pop(cogId, None)
            return Task.done
        rx, ry = pos

        r2 = GameConsts.CogRollHitRadius * GameConsts.CogRollHitRadius
        for other in list(self._activeMinions()):
            if other.doId == cogId or other.doId in cog._rollHitIds:
                continue
            if other.cogState not in ('walking', 'cowering'):
                continue
            oPos = other.getCurrentPos(now)
            if not oPos:
                continue
            if (oPos[0] - rx) ** 2 + (oPos[1] - ry) ** 2 <= r2:
                cog._rollHitIds.add(other.doId)
                cog._rollComboCount += 1
                deltaLaff = min(GameConsts.MaxComboMultiplier, cog._rollComboCount)
                self._laffBank += deltaLaff
                self.memoCount = self._laffBank
                self._bestCombo = max(self._bestCombo, cog._rollComboCount)
                self._defeatMinion(other, GameConsts.DefeatExploded, countScore=True)
                self.sendUpdate('announceCombo', [min(255, cog._rollComboCount), min(255, deltaLaff), rx, ry])
                self.d_setCraneGameState()

        if self._bossCog and not self._bossCog.defeated and self._bossState in (GameConsts.BossIdle, GameConsts.BossCharging):
            bPos = self._bossCog.getCurrentPos(now)
            if bPos and (bPos[0] - rx) ** 2 + (bPos[1] - ry) ** 2 <= GameConsts.BossHitRadius * GameConsts.BossHitRadius:
                self._damageBoss(1, rx, ry)
                self._finishRollingCog(cog)
                return Task.done

        if now >= cog._rollStartTime + rollDur:
            self._finishRollingCog(cog)
            return Task.done
        return Task.again

    def _finishRollingCog(self, cog):
        self._rollTasks.pop(cog.doId, None)
        if not cog.defeated:
            self._laffBank += 1
            self.memoCount = self._laffBank
            self._bestCombo = max(self._bestCombo, max(1, cog._rollComboCount))
            self._defeatMinion(cog, GameConsts.DefeatExploded, countScore=True)
            self.d_setCraneGameState()
            self._checkOvertimeComplete()

    def handleCraneReleasedCog(self, crane):
        cogId = crane.grabbedCogId
        if not cogId:
            return
        cog = self._cogs.get(cogId)
        if not cog or cog.defeated or cog.isDeleted():
            return
        cog.grabbedByCraneId = 0
        cx, cy = self._getCraneTargetXY(crane.index)
        sx = max(GameConsts.ArenaMinX + 2.0, min(GameConsts.ArenaMaxX - 2.0, cx))
        sy = max(GameConsts.ArenaMinY + 2.0, min(GameConsts.ArenaMaxY - 2.0, cy + 8.0))
        if self._bossState == GameConsts.BossCharging:
            tx, ty = self._getCraneTargetXY(cog.targetCraneIndex)
            cog.setCowerState(sx, sy, (tx, ty))
        else:
            tx, ty = self._getCraneTargetXY(cog.targetCraneIndex)
            now = globalClock.getFrameTime()
            speed = GameConsts.getCogWalkSpeed(self.getDifficulty())
            walkDur = cog.setPathState('walking', sx, sy, tx, ty, speed, now)
            self._scheduleMinionArrival(cog.doId, walkDur)

    def _findCraneForAvatar(self, avId):
        for crane in self._cranes:
            if crane and not crane.isDeleted() and crane.avId == avId and crane.state == 'Controlled':
                return crane
        return None

    def _scheduleBossDisrupt(self):
        if self._bossDisruptTaskName:
            taskMgr.remove(self._bossDisruptTaskName)
        delay = random.uniform(*GameConsts.BossDisruptIntervalRange)
        self._bossDisruptTaskName = self.uniqueName('bossDisrupt')
        taskMgr.doMethodLater(delay, self._bossDisruptTask, self._bossDisruptTaskName)

    def _bossDisruptTask(self, task):
        self._bossDisruptTaskName = None
        if not self._isGameRunning() or self._phase != GameConsts.PhaseActive:
            return Task.done
        if self._bossCog and not self._bossCog.defeated and self._bossState == GameConsts.BossIdle:
            controlled = self._getControlledCranes()
            if controlled:
                holding = [c for c in controlled if c.objectId or c.grabbedCogId]
                target = random.choice(holding if holding else controlled)
                self._bossCog.d_setBossAction(GameConsts.BossActAttackCrane)
                if target.objectId:
                    obj = self.air.doId2do.get(target.objectId)
                    if obj and not obj.isDeleted() and obj.state == 'Grabbed':
                        obj.request('Dropped', target.avId, target.doId)
                if target.grabbedCogId:
                    self.handleCraneReleasedCog(target)
                    target.grabbedCogId = 0
                hDelta = random.choice([-18, -14, 14, 18])
                self.sendUpdate('disruptCrane', [target.index, hDelta])
        self._scheduleBossDisrupt()
        return Task.done

    def _scheduleBossCharge(self):
        if self._bossChargeTaskName:
            taskMgr.remove(self._bossChargeTaskName)
        delay = random.uniform(*GameConsts.BossChargeIntervalRange)
        self._bossChargeTaskName = self.uniqueName('bossCharge')
        taskMgr.doMethodLater(delay, self._bossChargeTask, self._bossChargeTaskName)

    def _bossChargeTask(self, task):
        self._bossChargeTaskName = None
        if not self._isGameRunning() or self._phase != GameConsts.PhaseActive:
            return Task.done
        if not self._bossCog or self._bossCog.defeated or self._bossState != GameConsts.BossIdle:
            self._scheduleBossCharge()
            return Task.done

        self._bossState = GameConsts.BossCharging
        self.d_setBossStatus()
        self._bossCog.d_setBossAction(GameConsts.BossActTauntCharge)

        now = globalClock.getFrameTime()
        for cog in self._activeMinions():
            if cog.cogState == 'walking':
                pos = cog.getCurrentPos(now) or cog._pathStart
                tName = self._cogTasks.pop(cog.doId, None)
                if tName:
                    taskMgr.remove(tName)
                cog.setCowerState(pos[0], pos[1], cog._pathEnd)

        sx, sy = self._bossCog.getCurrentPos(now) or (GameConsts.BossIdlePos[0], GameConsts.BossIdlePos[1])
        ex, ey = GameConsts.BossChargeTargetPos[0], GameConsts.BossChargeTargetPos[1]
        speed = GameConsts.getBossChargeSpeed(self.getDifficulty())
        chargeDur = self._bossCog.setPathState('boss_charging', sx, sy, ex, ey, speed, now)
        self._bossMoveTaskName = self.uniqueName('bossChargeArrive')
        taskMgr.doMethodLater(chargeDur, self._handleBossReachedCenter, self._bossMoveTaskName)
        return Task.done

    def _handleBossReachedCenter(self, task=None):
        self._bossMoveTaskName = None
        if not self._isGameRunning():
            return Task.done
        if not self._bossCog or self._bossCog.defeated or self._bossState != GameConsts.BossCharging:
            return Task.done

        self._bossCog.d_setBossAction(GameConsts.BossActAttackAll)
        dmg = GameConsts.getBossDamage(self.getDifficulty())
        for crane in self._getControlledCranes():
            av = self.air.doId2do.get(crane.avId)
            if av and av.getHp() > 0:
                av.takeDamage(dmg, quietly=0)

        now = globalClock.getFrameTime()
        sx, sy = self._bossCog.getCurrentPos(now) or (GameConsts.BossChargeTargetPos[0], GameConsts.BossChargeTargetPos[1])
        ex, ey = GameConsts.BossIdlePos[0], GameConsts.BossIdlePos[1]
        retreatDur = self._bossCog.setPathState('boss_retreating', sx, sy, ex, ey, 8.0, now)
        self._bossMoveTaskName = self.uniqueName('bossRetreatDone')
        taskMgr.doMethodLater(retreatDur, self._handleBossRetreatDone, self._bossMoveTaskName)
        self._resumeCoweringMinions()
        self._checkOvertimeComplete()
        return Task.done

    def _handleBossRetreatDone(self, task=None):
        self._bossMoveTaskName = None
        if not self._isGameRunning():
            return Task.done
        if self._bossCog and not self._bossCog.defeated:
            self._bossCog.cogState = 'boss_idle'
            self._bossCog._pathStart = (GameConsts.BossIdlePos[0], GameConsts.BossIdlePos[1])
            self._bossCog._pathEnd = self._bossCog._pathStart
            self._bossState = GameConsts.BossIdle
            self.d_setBossStatus()
            if self._phase == GameConsts.PhaseOvertime:
                self._despawnBossForOvertime()
                self._checkOvertimeComplete()
            else:
                self._scheduleBossCharge()
        return Task.done

    def _damageBoss(self, dmg, hx, hy):
        boss = self._bossCog
        if not boss or boss.defeated:
            return
        boss.hp = max(0, boss.hp - dmg)
        if boss.hp > 0:
            boss.d_setBossAction(GameConsts.BossActHitReact)
            self.d_setBossStatus()
            return

        if self._bossMoveTaskName:
            taskMgr.remove(self._bossMoveTaskName)
            self._bossMoveTaskName = None
        boss.defeated = True
        boss.cogState = 'defeated'
        self._bossState = GameConsts.BossDefeated
        boss.d_setDefeated(GameConsts.DefeatExploded)
        self._laffBank += GameConsts.BossDefeatLaffBonus
        self._cogsDefeated += 1
        self.memoCount = self._laffBank
        self.sendUpdate('announceCombo', [1, GameConsts.BossDefeatLaffBonus, hx, hy])
        self.d_setBossStatus()
        self.d_setCraneGameState()

        bossId = boss.doId
        self._bossCog = None
        dName = self.uniqueName('bossDespawn-%s' % bossId)
        taskMgr.doMethodLater(1.5, self._despawnBossObjTask, dName, extraArgs=[boss])
        self._resumeCoweringMinions()

        if self._phase == GameConsts.PhaseActive:
            self._bossRespawnTaskName = self.uniqueName('bossRespawn')
            taskMgr.doMethodLater(GameConsts.BossRespawnDelay, self._spawnBossCog, self._bossRespawnTaskName)
            self._scheduleBossCharge()
        else:
            self._checkOvertimeComplete()

    @staticmethod
    def _despawnBossObjTask(boss, task=None):
        if boss and not boss.isDeleted():
            boss.requestDelete()
        return Task.done

    def _resumeCoweringMinions(self):
        now = globalClock.getFrameTime()
        speed = GameConsts.getCogWalkSpeed(self.getDifficulty())
        for cog in self._activeMinions():
            if cog.cogState == 'cowering':
                sx, sy = cog._pathStart
                tx, ty = cog._resumeTarget or self._getCraneTargetXY(cog.targetCraneIndex)
                walkDur = cog.setPathState('walking', sx, sy, tx, ty, speed, now)
                self._scheduleMinionArrival(cog.doId, walkDur)

    def _despawnBossForOvertime(self):
        if self._bossCog and not self._bossCog.isDeleted():
            boss = self._bossCog
            self._bossCog = None
            self._bossState = GameConsts.BossNone
            self.d_setBossStatus()
            boss.requestDelete()

    def _scheduleGameDone(self):
        timeLeft = GameConsts.Settings.GameDuration.get() - (globalClock.getRealTime() - self.getStartTime())
        if timeLeft > 0:
            self._gameDoneEvent = self.uniqueName('craneGameDone')
            taskMgr.doMethodLater(timeLeft, self._gameDoneDL, self._gameDoneEvent)
        else:
            self._gameDoneDL()

    def _gameDoneDL(self, task=None):
        self._gameDoneEvent = None
        if not self._isGameRunning() or self._phase != GameConsts.PhaseActive:
            return Task.done if task else None
        self._phase = GameConsts.PhaseOvertime
        if self._spawnTaskName:
            taskMgr.remove(self._spawnTaskName)
            self._spawnTaskName = None
        if self._bossDisruptTaskName:
            taskMgr.remove(self._bossDisruptTaskName)
            self._bossDisruptTaskName = None
        if self._bossChargeTaskName:
            taskMgr.remove(self._bossChargeTaskName)
            self._bossChargeTaskName = None
        if self._bossRespawnTaskName:
            taskMgr.remove(self._bossRespawnTaskName)
            self._bossRespawnTaskName = None

        if self._bossState == GameConsts.BossIdle:
            self._despawnBossForOvertime()

        self.d_setCraneGameState()
        if not self._checkOvertimeComplete():
            self._overtimeSafetyTaskName = self.uniqueName('craneOvertimeCap')
            taskMgr.doMethodLater(GameConsts.OvertimeSafetyCap, self._overtimeSafetyFinish, self._overtimeSafetyTaskName)
        return Task.done if task else None

    def _overtimeSafetyFinish(self, task=None):
        self._overtimeSafetyTaskName = None
        if self._isGameRunning() and self._phase != GameConsts.PhaseDone:
            self._phase = GameConsts.PhaseDone
            self.d_setCraneGameState()
            self._handleGameFinished()
        return Task.done

    def _checkOvertimeComplete(self):
        if self._phase != GameConsts.PhaseOvertime or not self._isGameRunning():
            return False
        if self._activeMinions():
            return False
        if self._bossCog and not self._bossCog.defeated and self._bossState == GameConsts.BossCharging:
            return False
        self._phase = GameConsts.PhaseDone
        self.d_setCraneGameState()
        self._handleGameFinished()
        return True

    def _cleanupGameTasks(self):
        for attr in (
            '_spawnTaskName', '_bossDisruptTaskName', '_bossChargeTaskName',
            '_bossRespawnTaskName', '_bossMoveTaskName', '_overtimeSafetyTaskName',
            '_gameDoneEvent', '_finishDoneEvent',
        ):
            tName = getattr(self, attr, None)
            if tName:
                taskMgr.remove(tName)
                setattr(self, attr, None)
        for tName in list(self._cogTasks.values()):
            taskMgr.remove(tName)
        self._cogTasks.clear()
        for tName in list(self._rollTasks.values()):
            taskMgr.remove(tName)
        self._rollTasks.clear()

    def _cleanupCogs(self):
        if self._bossCog and not self._bossCog.isDeleted():
            self._bossCog.requestDelete()
        self._bossCog = None
        self._bossState = GameConsts.BossNone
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
        target = GameConsts.getTargetLaffBank(self.getDifficulty(), max(1, self.getNumPlayers()))
        self._laffBank = max(self._laffBank, target)
        self.memoCount = self._laffBank
        self._phase = GameConsts.PhaseDone
        self.d_setCraneGameState()
        self._handleGameFinished(overrideEndless=True)

    def _handleGameEnd(self):
        target = GameConsts.getTargetLaffBank(self.getDifficulty(), max(1, self.getNumPlayers()))
        self._laffBank = max(self._laffBank, target)
        self.memoCount = self._laffBank
        self._phase = GameConsts.PhaseDone
        self.d_setCraneGameState()
        DistCogdoLevelGameAI._handleGameEnd(self)

    def enterFinish(self):
        DistCogdoLevelGameAI.enterFinish(self)
        target = GameConsts.getTargetLaffBank(self.getDifficulty(), max(1, self.getNumPlayers()))
        score = min(1.0, self._laffBank / float(max(1, target)))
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
