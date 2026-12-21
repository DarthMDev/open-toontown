from otp.ai.AIBaseGlobal import *
from direct.directnotify import DirectNotifyGlobal
import random
from toontown.suit import SuitDNA
from . import CogDisguiseGlobals
from panda3d.core import ConfigVariableDouble
from toontown.toonbase.ToontownBattleGlobals import getInvasionMultiplier
from functools import reduce
MeritMultiplier = 0.5
# CHG-01: every merit, Cog Buck, Jury Notice and Stock Option is earned at 2x; set to 1.0 for the original rate.
BaselineMeritMultiplier = ConfigVariableDouble('merit-baseline-multiplier', 2.0)

class PromotionManagerAI:
    notify = DirectNotifyGlobal.directNotify.newCategory('PromotionManagerAI')

    def __init__(self, air):
        self.air = air

    def getPercentChance(self):
        return 100.0

    def recoverMerits(self, av, cogList, zoneId, multiplier = 1, extraMerits = None):
        avId = av.getDoId()
        meritsRecovered = [0,
         0,
         0,
         0]
        if extraMerits is None:
            extraMerits = [0,
             0,
             0,
             0]
        baseline = BaselineMeritMultiplier.value
        if self.air.suitInvasionManager.getInvading():
            multiplier *= getInvasionMultiplier()
        for i in range(len(extraMerits)):
            if CogDisguiseGlobals.isSuitComplete(av.getCogParts(), i):
                meritsRecovered[i] += int(round(extraMerits[i] * baseline))
                self.notify.debug('recoverMerits: extra merits = %s' % extraMerits[i])

        self.notify.debug('recoverMerits: multiplier = %s' % multiplier)
        for cogDict in cogList:
            dept = SuitDNA.suitDepts.index(cogDict['track'])
            if avId in cogDict['activeToons']:
                if CogDisguiseGlobals.isSuitComplete(av.getCogParts(), SuitDNA.suitDepts.index(cogDict['track'])):
                    self.notify.debug('recoverMerits: checking against cogDict: %s' % cogDict)
                    rand = random.random() * 100
                    if rand <= self.getPercentChance() and not cogDict['isVirtual']:
                        merits = cogDict['level'] * MeritMultiplier
                        merits = int(round(merits))
                        if cogDict['hasRevives']:
                            merits *= 2
                        merits = merits * multiplier
                        merits = int(round(merits))
                        merits = int(round(merits * baseline))
                        meritsRecovered[dept] += merits
                        self.notify.debug('recoverMerits: merits = %s' % merits)
                    else:
                        self.notify.debug('recoverMerits: virtual cog!')

        if meritsRecovered != [0,
         0,
         0,
         0]:
            actualCounted = [0,
             0,
             0,
             0]
            merits = av.getCogMerits()
            for i in range(len(meritsRecovered)):
                maxMerits = CogDisguiseGlobals.getTotalMerits(av, i)
                if maxMerits:
                    if merits[i] + meritsRecovered[i] <= maxMerits:
                        actualCounted[i] = meritsRecovered[i]
                        merits[i] += meritsRecovered[i]
                    elif merits[i] < maxMerits:
                        actualCounted[i] = maxMerits - merits[i]
                        merits[i] = maxMerits
                    # else: already at/over the requirement: keep what they have, add nothing
                    av.b_setCogMerits(merits)

            if reduce(lambda x, y: x + y, actualCounted):
                self.air.writeServerEvent('merits', avId, '%s|%s|%s|%s' % tuple(actualCounted))
                self.notify.debug('recoverMerits: av %s recovered merits %s' % (avId, actualCounted))
        return meritsRecovered
