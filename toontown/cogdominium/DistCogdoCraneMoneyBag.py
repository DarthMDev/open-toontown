from panda3d.core import *
from direct.interval.IntervalGlobal import *
from direct.directnotify import DirectNotifyGlobal
from toontown.toonbase import ToontownGlobals
from otp.otpbase import OTPGlobals
from toontown.cogdominium.DistCogdoCraneObject import DistCogdoCraneObject
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts


class DistCogdoCraneMoneyBag(DistCogdoCraneObject):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistCogdoCraneMoneyBag')
    grabPos = (0, 0, GameConsts.Settings.MoneyBagGrabHeight.get())
    craneFrictionCoef = 0.2
    craneSlideSpeed = 14
    craneRotateSpeed = 20
    wantsWatchDrift = 1

    def __init__(self, cr):
        DistCogdoCraneObject.__init__(self, cr)
        NodePath.__init__(self, 'object')
        self.index = None
        self._exploded = False
        self.flyToMagnetSfx = loader.loadSfx('phase_5/audio/sfx/TL_rake_throw_only.ogg')
        self.hitMagnetSfx = loader.loadSfx('phase_5/audio/sfx/AA_drop_safe.ogg')
        self.toMagnetSoundInterval = Parallel(
            SoundInterval(self.flyToMagnetSfx, duration=ToontownGlobals.CashbotBossToMagnetTime, node=self),
            Sequence(
                Wait(ToontownGlobals.CashbotBossToMagnetTime - 0.02),
                SoundInterval(self.hitMagnetSfx, duration=1.0, node=self),
            ),
        )
        self.hitFloorSfx = loader.loadSfx('phase_5/audio/sfx/AA_drop_bigweight_miss.ogg')
        self.hitFloorSoundInterval = SoundInterval(self.hitFloorSfx, node=self)

    def announceGenerate(self):
        DistCogdoCraneObject.announceGenerate(self)
        self.name = 'moneyBag-%s' % self.doId
        self.setName(self.name)
        self.craneGame.moneyBag.copyTo(self)
        self.shadow = NodePath('notAShadow')
        self.collisionNode.setName('moneyBag')
        cs = CollisionSphere(0, 0, 4, 4)
        self.collisionNode.addSolid(cs)
        self.craneGame.moneyBags[self.index] = self
        self.setupPhysics('moneyBag')
        self.resetToInitialPosition()

    def disable(self):
        if self.craneGame and self.index in self.craneGame.moneyBags:
            del self.craneGame.moneyBags[self.index]
        DistCogdoCraneObject.disable(self)

    def hideShadows(self):
        self.shadow.hide()

    def showShadows(self):
        self.shadow.show()

    def getMinImpact(self):
        return ToontownGlobals.CashbotBossSafeNewImpact

    def _triggerExplode(self):
        if self._exploded or self.avId != localAvatar.doId:
            return
        self._exploded = True
        pos = self.getPos(render)
        self.deactivatePhysics()
        self.stopPosHprBroadcast()
        self.hide()
        if self.craneGame:
            self.craneGame.sendUpdate('requestBagExplode', [self.doId, pos.x, pos.y, pos.z])

    def doHitFloor(self, entry):
        self._triggerExplode()

    def doHitWall(self, entry):
        self._triggerExplode()

    def doHitCraneCog(self, entry):
        self._triggerExplode()

    def onStoppedDrifting(self):
        cx, cy = GameConsts.SceneRootPos[0], GameConsts.SceneRootPos[1]
        dx = self.getX() - cx
        dy = self.getY() - cy
        if dx * dx + dy * dy > 65.0 * 65.0 or self.getZ() < GameConsts.FloorZ - 4.0:
            self.fellOut()
        else:
            DistCogdoCraneObject.onStoppedDrifting(self)

    def resetToInitialPosition(self):
        posHpr = GameConsts.MoneyBagPosHprs[self.index]
        self.setPosHpr(*posHpr)
        self.physicsObject.setVelocity(0, 0, 0)

    def fellOut(self):
        self.deactivatePhysics()
        self.d_requestInitial()

    def setIndex(self, index):
        self.index = index

    def setObjectState(self, state, avId, craneId):
        if state == 'I':
            self.demand('Initial')
        else:
            DistCogdoCraneObject.setObjectState(self, state, avId, craneId)

    def d_requestInitial(self):
        self.sendUpdate('requestInitial')

    def enterLocalGrabbed(self, avId, craneId):
        self._exploded = False
        self.show()
        DistCogdoCraneObject.enterLocalGrabbed(self, avId, craneId)

    def enterGrabbed(self, avId, craneId):
        self._exploded = False
        self.show()
        DistCogdoCraneObject.enterGrabbed(self, avId, craneId)

    def enterInitial(self):
        self._exploded = False
        self.deactivatePhysics()
        self.resetToInitialPosition()
        self.show()
        self.showShadows()

    def exitInitial(self):
        pass

    if __dev__:

        def _handleMoneyBagGrabHeightChanged(self, height):
            grabPos = DistCogdoCraneMoneyBag.grabPos
            DistCogdoCraneMoneyBag.grabPos = (grabPos[0], grabPos[1], height)
