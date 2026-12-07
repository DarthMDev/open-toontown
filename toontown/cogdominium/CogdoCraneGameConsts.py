from direct.fsm.StatePush import StateVar
from otp.level.EntityStateVarSet import EntityStateVarSet
from toontown.cogdominium.CogdoEntityTypes import CogdoCraneGameSettings, CogdoCraneCogSettings
Settings = EntityStateVarSet(CogdoCraneGameSettings)
CogSettings = EntityStateVarSet(CogdoCraneCogSettings)
CranePosHprs = [(13.4, -136.6, 6, -45, 0, 0),
 (13.4, -91.4, 6, -135, 0, 0),
 (58.6, -91.4, 6, 135, 0, 0),
 (58.6, -136.6, 6, 45, 0, 0)]
MoneyBagPosHprs = [[77.2 - 84,
  -329.3 + 201,
  0,
  -90,
  0,
  0],
 [77.1 - 84,
  -302.7 + 201,
  0,
  -90,
  0,
  0],
 [165.7 - 84,
  -326.4 + 201,
  0,
  90,
  0,
  0],
 [165.5 - 84,
  -302.4 + 201,
  0,
  90,
  0,
  0],
 [107.8 - 84,
  -359.1 + 201,
  0,
  0,
  0,
  0],
 [133.9 - 84,
  -359.1 + 201,
  0,
  0,
  0,
  0],
 [107.0 - 84,
  -274.7 + 201,
  0,
  180,
  0,
  0],
 [134.2 - 84,
  -274.7 + 201,
  0,
  180,
  0,
  0]]
for i in range(len(MoneyBagPosHprs)):
    MoneyBagPosHprs[i][2] += 6

TotalBarrels = 7
IntroDurationSeconds = 18.0
FinishDuration = 4.0
SceneRootPos = (35.84, -115.46, 6.46)
StompOMaticPos = (35.84, -115.46, 6.0)
FloorZ = 6.0
CogEntranceDistance = 42.0
CogMachineDistance = 7.5
MaxBagDistanceFromCenter = 55.0


def getCogTarget(difficulty, numPlayers):
    return min(16, 8 + int(round(difficulty * 4)) + max(0, numPlayers - 1) * 2)


def getCogWalkSpeed(difficulty):
    return 7.0 + difficulty * 3.0


def getCogSpawnPeriod(difficulty, numPlayers):
    return max(3.0, 6.5 - difficulty * 1.5 - max(0, numPlayers - 1) * 0.5)


def getMaxActiveCogs(difficulty, numPlayers):
    return min(6, 3 + (1 if difficulty >= 0.5 else 0) + (1 if numPlayers >= 3 else 0))
