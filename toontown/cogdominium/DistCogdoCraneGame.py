from functools import cmp_to_key
from panda3d.core import *
from panda3d.physics import *
from direct.directnotify.DirectNotifyGlobal import directNotify
from direct.interval.IntervalGlobal import Sequence, Parallel, Func, LerpScaleInterval, LerpColorScaleInterval
from direct.task.Task import Task
from otp.level import LevelConstants
from otp.otpbase import OTPGlobals
from toontown.cogdominium.CogdoCraneGameMovies import CogdoCraneGameIntro
from toontown.cogdominium.CogdoCraneGuiManager import CogdoCraneGuiManager
from toontown.cogdominium.CogdoGameAudioManager import CogdoGameAudioManager
from toontown.cogdominium.DistCogdoLevelGame import DistCogdoLevelGame
from toontown.cogdominium import CogdoCraneGameConsts as GameConsts
from toontown.cogdominium.CogdoCraneGameBase import CogdoCraneGameBase
from toontown.toonbase import ToontownIntervals
from toontown.toonbase import ToontownTimer
from toontown.toonbase import TTLocalizer as TTL
from toontown.toonbase import ToontownGlobals

CRANE_MUSIC_FILES = {
    'normal': 'phase_9/audio/bgm/CHQ_FACT_bg.ogg',
    'hurry': 'phase_7/audio/bgm/encntr_suit_winning_indoor.ogg',
}

class DistCogdoCraneGame(CogdoCraneGameBase, DistCogdoLevelGame):
    notify = directNotify.newCategory('DistCogdoCraneGame')

    def __init__(self, cr):
        DistCogdoLevelGame.__init__(self, cr)
        self.cranes = {}
        self.moneyBags = {}
        self._barrelsLeft = GameConsts.TotalBarrels
        self._cogsDefeated = 0
        self._cogTarget = 8
        self._gotInitialState = False
        self._guiMgr = None
        self._audioMgr = None
        self._introMovie = None
        self._stompOMatic = None
        self._shakeIval = None
        self._hurryMusic = False
        self._physicsTask = None
        self.stompSfx = None
        self.cogDefeatSfx = None

    def getTitle(self):
        return TTL.CogdoCraneGameTitle

    def getInstructions(self):
        return TTL.CogdoCraneGameInstructions

    def announceGenerate(self):
        DistCogdoLevelGame.announceGenerate(self)
        self.timer = ToontownTimer.ToontownTimer()
        self.timer.stash()
        if __dev__:
            self._durationChangedEvent = self.uniqueName('durationChanged')

    def disable(self):
        ToontownIntervals.cleanup('crane_present_timer')
        self._cleanupIntroMovie()
        if self._audioMgr:
            self._audioMgr.destroy()
            self._audioMgr = None
        if self._guiMgr:
            self._guiMgr.destroy()
            self._guiMgr = None
        if self.timer:
            self.timer.destroy()
            self.timer = None
        DistCogdoLevelGame.disable(self)
        return

    def setGameState(self, barrelsLeft, cogsDefeated, cogTarget):
        prevBarrels = self._barrelsLeft
        prevCogs = self._cogsDefeated
        self._barrelsLeft = barrelsLeft
        self._cogsDefeated = cogsDefeated
        self._cogTarget = cogTarget
        lostBarrel = self._gotInitialState and barrelsLeft < prevBarrels
        gainedCog = self._gotInitialState and cogsDefeated > prevCogs
        if self._guiMgr:
            self._guiMgr.setBarrels(barrelsLeft, GameConsts.TotalBarrels, pulse=lostBarrel)
            self._guiMgr.setCogs(cogsDefeated, cogTarget, pulse=gainedCog)

        if lostBarrel:
            if self.stompSfx:
                base.playSfx(self.stompSfx)
            self._triggerStompOMaticFeedback()
            if self._guiMgr:
                self._guiMgr.setMessageTemporary(
                    TTL.CogdoCraneBarrelStompedMessage,
                    duration=2.5,
                    color=(1.0, 0.85, 0.1, 1.0),
                )
            if barrelsLeft <= 2 and not self._hurryMusic and self.fsm and self.fsm.getCurrentState().getName() == 'Game':
                self._hurryMusic = True
                if self._audioMgr:
                    self._audioMgr.playMusic('hurry')
        self._gotInitialState = True

    def _triggerStompOMaticFeedback(self):
        if not self._stompOMatic:
            return
        if self._shakeIval:
            self._shakeIval.finish()
        self._shakeIval = Sequence(
            Parallel(
                LerpScaleInterval(self._stompOMatic, 0.12, Point3(1.15, 1.15, 0.85)),
                LerpColorScaleInterval(self._stompOMatic, 0.12, VBase4(1.0, 0.45, 0.45, 1.0)),
            ),
            Parallel(
                LerpScaleInterval(self._stompOMatic, 0.25, Point3(1.0, 1.0, 1.0), blendType='easeOut'),
                LerpColorScaleInterval(self._stompOMatic, 0.25, VBase4(1.0, 1.0, 1.0, 1.0)),
            ),
        )
        self._shakeIval.start()

    def _cleanupIntroMovie(self):
        if self._introMovie is not None:
            self._introMovie.end()
            self._introMovie.unload()
            self._introMovie = None

    def enterIntro(self):
        DistCogdoLevelGame.enterIntro(self, duration=GameConsts.IntroDurationSeconds)
        self._cleanupIntroMovie()
        self._introMovie = CogdoCraneGameIntro(self.getSceneRoot(), self.doId)
        self._introMovie.load()
        self._introMovie.play()
        if self._audioMgr:
            self._audioMgr.playMusic('normal')

    def exitIntro(self):
        self._cleanupIntroMovie()
        base.camLens.setMinFov(ToontownGlobals.DefaultCameraFov / (4. / 3.))
        DistCogdoLevelGame.exitIntro(self)
        self.stashEntranceElevator()

    def enterLoaded(self):
        DistCogdoLevelGame.enterLoaded(self)
        self.lightning = loader.loadModel('phase_10/models/cogHQ/CBLightning.bam')
        self.magnet = loader.loadModel('phase_10/models/cogHQ/CBMagnet.bam')
        self.craneArm = loader.loadModel('phase_10/models/cogHQ/CBCraneArm.bam')
        self.controls = loader.loadModel('phase_10/models/cogHQ/CBCraneControls.bam')
        self.stick = loader.loadModel('phase_10/models/cogHQ/CBCraneStick.bam')
        self.cableTex = self.craneArm.findTexture('MagnetControl')
        self.moneyBag = loader.loadModel('phase_10/models/cashbotHQ/MoneyBag')
        self.stompSfx = loader.loadSfx('phase_9/audio/sfx/CHQ_FACT_stomper_large.ogg')
        self.cogDefeatSfx = loader.loadSfx('phase_5/audio/sfx/AA_drop_safe.ogg')
        self.geomRoot = NodePath('geom')
        self.sceneRoot = self.geomRoot.attachNewNode('sceneRoot')
        self.sceneRoot.setPos(*GameConsts.SceneRootPos)

        self._stompOMatic = loader.loadModel('phase_10/models/cashbotHQ/CashBotHQCshRegister.bam')
        self._stompOMatic.reparentTo(self.geomRoot)
        self._stompOMatic.setPos(*GameConsts.StompOMaticPos)
        cn = CollisionNode('stompOMaticWall')
        cn.addSolid(CollisionTube(0, 0, 0, 0, 0, 10, 6.5))
        cn.setIntoCollideMask(OTPGlobals.WallBitmask | ToontownGlobals.PieBitmask)
        self._stompOMatic.attachNewNode(cn)

        self._guiMgr = CogdoCraneGuiManager()
        self._guiMgr.setBarrels(self._barrelsLeft, GameConsts.TotalBarrels)
        self._guiMgr.setCogs(self._cogsDefeated, self._cogTarget)
        self._audioMgr = CogdoGameAudioManager(CRANE_MUSIC_FILES, {}, self.geomRoot)
        self.physicsMgr = PhysicsManager()
        integrator = LinearEulerIntegrator()
        self.physicsMgr.attachLinearIntegrator(integrator)
        fn = ForceNode('gravity')
        self.fnp = self.geomRoot.attachNewNode(fn)
        gravity = LinearVectorForce(0, 0, GameConsts.Settings.Gravity.get())
        fn.addForce(gravity)
        self.physicsMgr.addLinearForce(gravity)
        self._gravityForce = gravity
        self._gravityForceNode = fn

    def getSceneRoot(self):
        return self.sceneRoot

    def privGotSpec(self, levelSpec):
        DistCogdoLevelGame.privGotSpec(self, levelSpec)
        levelMgr = self.getEntity(LevelConstants.LevelMgrEntId)
        self.endVault = levelMgr.geom
        self.endVault.reparentTo(self.geomRoot)
        self.endVault.findAllMatches('**/MagnetArms').detach()
        self.endVault.findAllMatches('**/Safes').detach()
        self.endVault.findAllMatches('**/MagnetControlsAll').detach()
        cn = self.endVault.find('**/wallsCollision').node()
        cn.setIntoCollideMask(OTPGlobals.WallBitmask | ToontownGlobals.PieBitmask | BitMask32.lowerOn(3) << 21)
        walls = self.endVault.find('**/RollUpFrameCillison')
        walls.detachNode()
        self.evWalls = self.replaceCollisionPolysWithPlanes(walls)
        self.evWalls.reparentTo(self.endVault)
        self.evWalls.stash()
        floor = self.endVault.find('**/EndVaultFloorCollision')
        floor.detachNode()
        self.evFloor = self.replaceCollisionPolysWithPlanes(floor)
        self.evFloor.reparentTo(self.endVault)
        self.evFloor.setName('floor')
        plane = CollisionPlane(Plane(Vec3(0, 0, 1), Point3(0, 0, -50)))
        planeNode = CollisionNode('dropPlane')
        planeNode.addSolid(plane)
        planeNode.setCollideMask(ToontownGlobals.PieBitmask)
        self.geomRoot.attachNewNode(planeNode)

    def replaceCollisionPolysWithPlanes(self, model):
        newCollisionNode = CollisionNode('collisions')
        newCollideMask = BitMask32(0)
        planes = []
        collList = model.findAllMatches('**/+CollisionNode')
        if not collList:
            collList = [model]
        for cnp in collList:
            cn = cnp.node()
            if not isinstance(cn, CollisionNode):
                self.notify.warning('Not a collision node: %s' % repr(cnp))
                break
            newCollideMask = newCollideMask | cn.getIntoCollideMask()
            for i in range(cn.getNumSolids()):
                solid = cn.getSolid(i)
                if isinstance(solid, CollisionPolygon):
                    plane = Plane(solid.getPlane())
                    planes.append(plane)
                else:
                    self.notify.warning('Unexpected collision solid: %s' % repr(solid))
                    newCollisionNode.addSolid(solid)

        newCollisionNode.setIntoCollideMask(newCollideMask)
        threshold = 0.1
        planes.sort(key=cmp_to_key(lambda p1, p2: p1.compareTo(p2, threshold)))
        lastPlane = None
        for plane in planes:
            if lastPlane == None or plane.compareTo(lastPlane, threshold) != 0:
                cp = CollisionPlane(plane)
                newCollisionNode.addSolid(cp)
                lastPlane = plane

        return NodePath(newCollisionNode)

    def exitLoaded(self):
        self._cleanupIntroMovie()
        if self._shakeIval:
            self._shakeIval.finish()
            self._shakeIval = None
        if self._stompOMatic:
            self._stompOMatic.removeNode()
            self._stompOMatic = None
        if self._audioMgr:
            self._audioMgr.destroy()
            self._audioMgr = None
        if self._guiMgr:
            self._guiMgr.destroy()
            self._guiMgr = None
        self.fnp.removeNode()
        self.physicsMgr.clearLinearForces()
        self.geomRoot.removeNode()
        self._gravityForce = None
        self._gravityForceNode = None
        DistCogdoLevelGame.exitLoaded(self)
        return

    def toCraneMode(self):
        if self.cr:
            place = self.cr.playGame.getPlace()
            if place and hasattr(place, 'fsm'):
                place.setState('crane')

    def enterVisible(self):
        DistCogdoLevelGame.enterVisible(self)
        self.geomRoot.reparentTo(render)

    def placeEntranceElev(self, elev):
        elev.setPos(-10.63, -113.64, 6.03)
        elev.setHpr(90, 0, 0)

    def enterGame(self):
        DistCogdoLevelGame.enterGame(self)
        self._hurryMusic = False
        self._physicsTask = taskMgr.add(self._doPhysics, self.uniqueName('physics'), priority=25)
        self.evWalls.stash()
        self._startTimer()
        if self._guiMgr:
            self._guiMgr.showHud()
        if self._audioMgr:
            self._audioMgr.playMusic('normal')
        if __dev__:
            self.accept(self._durationChangedEvent, self._startTimer)

    def _startTimer(self):
        timeLeft = max(0.0, GameConsts.Settings.GameDuration.get() - self.getCurrentGameTime())
        self.timer.posInTopRightCorner()
        self.timer.setTime(timeLeft)
        self.timer.countdown(timeLeft, self.timerExpired)
        self.timer.unstash()
        ToontownIntervals.cleanup('crane_present_timer')
        ToontownIntervals.start(
            ToontownIntervals.getPulseIval(
                self.timer, 'crane_present_timer', 1.3, duration=0.2, scale=self.timer.getScale()
            )
        )

    def _doPhysics(self, task):
        dt = globalClock.getDt()
        self.physicsMgr.doPhysics(dt)
        return Task.cont

    def exitGame(self):
        if __dev__:
            self.ignore(self._durationChangedEvent)
        if self._audioMgr:
            self._audioMgr.stopMusic()
        DistCogdoLevelGame.exitGame(self)
        if self._physicsTask:
            self._physicsTask.remove()
            self._physicsTask = None
        if self.timer:
            self.timer.stop()
            self.timer.stash()
        if self.cr:
            place = self.cr.playGame.getPlace()
            if place and hasattr(place, 'fsm') and place.fsm.getCurrentState().getName() == 'crane':
                place.setState('Game')

    def enterFinish(self):
        DistCogdoLevelGame.enterFinish(self)
        timeLeft = max(0.0, GameConsts.FinishDuration - (globalClock.getRealTime() - self.getFinishTime()))
        self.timer.setTime(timeLeft)
        self.timer.countdown(timeLeft, self.timerExpired)
        self.timer.unstash()
        if self._guiMgr:
            self._guiMgr.showResult(self._barrelsLeft > 0)

    def exitFinish(self):
        if self._guiMgr:
            self._guiMgr.hideHud()
            self._guiMgr.clearMessage()
        if self.timer:
            self.timer.stop()
            self.timer.stash()
        DistCogdoLevelGame.exitFinish(self)

    def timerExpired(self):
        pass

    if __dev__:

        def _handleGameDurationChanged(self, gameDuration):
            messenger.send(self._durationChangedEvent)

        def _handleGravityChanged(self, gravity):
            self.physicsMgr.removeLinearForce(self._gravityForce)
            self._gravityForceNode.removeForce(self._gravityForce)
            self._gravityForce = LinearVectorForce(0, 0, gravity)
            self.physicsMgr.addLinearForce(self._gravityForce)
            self._gravityForceNode.addForce(self._gravityForce)

        def _handleEmptyFrictionCoefChanged(self, coef):
            for crane in self.cranes.values():
                crane._handleEmptyFrictionCoefChanged(coef)

        def _handleRopeLinkMassChanged(self, mass):
            for crane in self.cranes.values():
                crane._handleRopeLinkMassChanged(mass)

        def _handleMagnetMassChanged(self, mass):
            for crane in self.cranes.values():
                crane._handleMagnetMassChanged(mass)

        def _handleMoneyBagGrabHeightChanged(self, height):
            for moneyBag in self.moneyBags.values():
                moneyBag._handleMoneyBagGrabHeightChanged(height)
