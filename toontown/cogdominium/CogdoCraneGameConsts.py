from direct.fsm.StatePush import StateVar
from otp.level.EntityStateVarSet import EntityStateVarSet
from toontown.cogdominium.CogdoEntityTypes import CogdoCraneGameSettings, CogdoCraneCogSettings

Settings = EntityStateVarSet(CogdoCraneGameSettings)
CogSettings = EntityStateVarSet(CogdoCraneCogSettings)

# Four cranes arranged in a South-facing-North arc in EndVault, ordered center-outward
# so solo and duo teams are centered facing the back door (SlidingDoor) and Moneybags.
CranePosHprs = [
    (27.5, -124.0, 6.0, -5.0, 0, 0),
    (45.5, -124.0, 6.0, 5.0, 0, 0),
    (9.5, -121.0, 6.0, -18.0, 0, 0),
    (63.5, -121.0, 6.0, 18.0, 0, 0),
]

# Eight money-bag supply piles lining the side walls and crane supply zones.
MoneyBagPosHprs = [
    [18.5, -114.0, 6.0, 0, 0, 0],
    [36.5, -114.0, 6.0, 0, 0, 0],
    [54.5, -114.0, 6.0, 0, 0, 0],
    [-2.5, -112.0, 6.0, -90, 0, 0],
    [75.5, -112.0, 6.0, 90, 0, 0],
    [-2.5, -100.0, 6.0, -90, 0, 0],
    [75.5, -100.0, 6.0, 90, 0, 0],
    [36.5, -103.0, 6.0, 0, 0, 0],
]

TotalBarrels = 7
IntroDurationSeconds = 18.0
FinishDuration = 6.0
OvertimeSafetyCap = 45.0

SceneRootPos = (36.5, -113.8, 6.0)
FloorZ = 6.0
ArenaMinX = -10.0
ArenaMaxX = 83.0
ArenaMinY = -160.0
ArenaMaxY = -67.0
BackDoorPos = (36.5, -68.0, 6.0)
BossIdlePos = (36.5, -75.0, 6.0)
BossChargeTargetPos = (36.5, -104.0, 6.0)
BossEntranceId = 255

MoneyBagAoeRadius = 15.0
MoneyBagRespawnDelay = 1.2
CogRollSpeed = 55.0
CogRollHitRadius = 5.5
BossHitRadius = 7.5
CogCraneHitDistance = 6.0
MaxComboMultiplier = 5
BossDefeatLaffBonus = 5

BossChargeIntervalRange = (34.0, 44.0)
BossDisruptIntervalRange = (11.0, 16.0)
BossRespawnDelay = 20.0

PhaseActive = 0
PhaseOvertime = 1
PhaseDone = 2

BossNone = 0
BossIdle = 1
BossCharging = 2
BossDefeated = 3

BossActTauntCharge = 1
BossActAttackCrane = 2
BossActHitReact = 3
BossActAttackAll = 4

DefeatExploded = 0
DefeatZapped = 1


def getCogWalkSpeed(difficulty):
    return 6.5 + difficulty * 2.5


def getBossChargeSpeed(difficulty):
    return 3.0 + difficulty * 0.8


def getWaveSize(difficulty, numPlayers, waveNum):
    return min(10, 3 + int(round(difficulty * 2)) + max(0, numPlayers - 1) + min(3, waveNum // 2))


def getWaveSpawnInterval(difficulty, numPlayers):
    return max(1.4, 2.8 - difficulty * 0.6 - max(0, numPlayers - 1) * 0.2)


def getWavePause(difficulty):
    return max(3.0, 5.0 - difficulty * 1.0)


def getMaxActiveMinions(difficulty, numPlayers):
    return min(10, 4 + int(round(difficulty * 2)) + max(0, numPlayers - 1) * 2)


def getBossMaxHp(difficulty, numPlayers):
    return min(6, 3 + (1 if difficulty >= 0.5 else 0) + (1 if numPlayers >= 3 else 0))


def getMinionDamage(difficulty):
    return int(round(4 + difficulty * 4))


def getBossDamage(difficulty):
    return int(round(8 + difficulty * 6))


def getTargetLaffBank(difficulty, numPlayers):
    return 18 + int(round(difficulty * 12)) + max(0, numPlayers - 1) * 10


def computeComboLaff(hitCount):
    return sum(min(MaxComboMultiplier, i) for i in range(1, hitCount + 1))
