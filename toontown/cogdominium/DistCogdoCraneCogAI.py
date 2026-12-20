import math
from direct.distributed.ClockDelta import globalClockDelta
from direct.distributed.DistributedObjectAI import DistributedObjectAI
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts


class DistCogdoCraneCogAI(DistributedObjectAI):

    def __init__(self, air, game, dna, entranceId, spawnTime, maxHp=1):
        DistributedObjectAI.__init__(self, air)
        self._gameId = game.doId
        self._dna = dna
        self._entranceId = entranceId
        self._spawnTime = spawnTime
        self.isBoss = entranceId == GameConsts.BossEntranceId
        self.hp = maxHp
        self.maxHp = maxHp
        self.cogState = 'boss_idle' if self.isBoss else 'idle'
        self.defeated = False
        self.targetCraneIndex = 0
        self.grabbedByCraneId = 0

        self._pathStart = (GameConsts.BossIdlePos[0], GameConsts.BossIdlePos[1])
        self._pathEnd = self._pathStart
        self._pathSpeed = 0.0
        self._pathStartTime = spawnTime
        self._pathDuration = 0.0
        self._resumeTarget = None

        self._rollStart = (0.0, 0.0)
        self._rollEnd = (0.0, 0.0)
        self._rollStartTime = 0.0
        self._rollDuration = 0.0
        self._rollHitIds = set()
        self._rollComboCount = 0

    def getGameId(self):
        return self._gameId

    def getEntranceId(self):
        return self._entranceId

    def getDNAString(self):
        return self._dna.makeNetString()

    def getSpawnInfo(self):
        return (self._entranceId, globalClockDelta.localToNetworkTime(self._spawnTime))

    def setPathState(self, cogState, sx, sy, ex, ey, speed, now):
        self.cogState = cogState
        self._pathStart = (sx, sy)
        self._pathEnd = (ex, ey)
        self._pathSpeed = speed
        self._pathStartTime = now
        dist = math.hypot(ex - sx, ey - sy)
        self._pathDuration = dist / max(0.5, speed)
        self.d_setPath(sx, sy, ex, ey, speed, now)
        return self._pathDuration

    def setCowerState(self, x, y, resumeTarget):
        self.cogState = 'cowering'
        self._resumeTarget = resumeTarget
        self._pathStart = (x, y)
        self._pathEnd = (x, y)
        self._pathDuration = 0.0
        self.d_setCowering(1, x, y)

    def setRollState(self, sx, sy, ex, ey, now):
        self.cogState = 'rolling'
        self._rollStart = (sx, sy)
        self._rollEnd = (ex, ey)
        self._rollStartTime = now
        dist = math.hypot(ex - sx, ey - sy)
        self._rollDuration = max(0.1, dist / GameConsts.CogRollSpeed)
        self._rollHitIds.clear()
        self._rollComboCount = 0
        self.d_setRolling(sx, sy, ex, ey, now)
        return self._rollDuration

    def getCurrentPos(self, now=None):
        if self.defeated or self.cogState == 'grabbed':
            return None
        if now is None:
            now = globalClock.getFrameTime()
        if self.cogState in ('walking', 'boss_charging', 'boss_retreating'):
            if self._pathDuration <= 0.0:
                return self._pathEnd
            t = max(0.0, min(1.0, (now - self._pathStartTime) / self._pathDuration))
            return (
                self._pathStart[0] + (self._pathEnd[0] - self._pathStart[0]) * t,
                self._pathStart[1] + (self._pathEnd[1] - self._pathStart[1]) * t,
            )
        if self.cogState == 'rolling':
            if self._rollDuration <= 0.0:
                return self._rollEnd
            t = max(0.0, min(1.0, (now - self._rollStartTime) / self._rollDuration))
            return (
                self._rollStart[0] + (self._rollEnd[0] - self._rollStart[0]) * t,
                self._rollStart[1] + (self._rollEnd[1] - self._rollStart[1]) * t,
            )
        return self._pathStart

    def d_setPath(self, sx, sy, ex, ey, speed, now):
        self.sendUpdate('setPath', [sx, sy, ex, ey, speed, globalClockDelta.localToNetworkTime(now)])

    def d_setCowering(self, isCowering, x, y):
        self.sendUpdate('setCowering', [isCowering, x, y])

    def d_setGrabbed(self, craneId):
        self.sendUpdate('setGrabbed', [craneId])

    def d_setRolling(self, sx, sy, ex, ey, now):
        self.sendUpdate('setRolling', [sx, sy, ex, ey, globalClockDelta.localToNetworkTime(now)])

    def d_setBossMode(self, isBoss, hp, maxHp):
        self.sendUpdate('setBossMode', [1 if isBoss else 0, hp, maxHp])

    def d_setBossAction(self, actionCode):
        self.sendUpdate('setBossAction', [actionCode])

    def d_setDefeated(self, reason=GameConsts.DefeatExploded):
        self.sendUpdate('setDefeated', [reason])
