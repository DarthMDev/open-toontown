from panda3d.core import *
from toontown.toonbase import ToontownGlobals
from otp.otpbase import OTPGlobals
from toontown.cogdominium.DistCogdoCraneObjectAI import DistCogdoCraneObjectAI
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts

class DistCogdoCraneMoneyBagAI(DistCogdoCraneObjectAI):
    wantsWatchDrift = 1

    def __init__(self, air, craneGame, index):
        DistCogdoCraneObjectAI.__init__(self, air, craneGame)
        self.index = index
        self.avoidHelmet = 0
        cn = CollisionNode('sphere')
        cs = CollisionSphere(0, 0, 0, 6)
        cn.addSolid(cs)
        self.attachNewNode(cn)

    def resetToInitialPosition(self):
        posHpr = GameConsts.MoneyBagPosHprs[self.index]
        self.setPosHpr(*posHpr)

    def getIndex(self):
        return self.index

    def hitBoss(self, impact):
        pass

    def requestInitial(self):
        avId = self.air.getAvatarIdFromSender()
        if not self.craneGame:
            return
        if avId == self.avId or (avId in self.craneGame.getToonIds() and self.state in ('Free', 'WaitFree', 'SlidingFloor')):
            self.demand('Initial')

    def enterGrabbed(self, avId, craneId):
        DistCogdoCraneObjectAI.enterGrabbed(self, avId, craneId)
        self.avoidHelmet = 0

    def enterInitial(self):
        self.stopWaitFree()
        self.avoidHelmet = 0
        self.avId = 0
        self.craneId = 0
        self.resetToInitialPosition()
        self.d_setObjectState('I', 0, 0)

    def exitInitial(self):
        pass

    def enterFree(self):
        DistCogdoCraneObjectAI.enterFree(self)
        self.avoidHelmet = 0
