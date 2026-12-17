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
        self._laffBank = 0
        self._cogsDefeated = 0
        self._bestCombo = 0
        self._waveNum = 0
        self._phase = GameConsts.PhaseActive
        self._bossState = GameConsts.BossNone
        self._gotInitialState = False
        self._guiMgr = None
        self._audioMgr = None
        self._introMovie = None
        self._hurryMusic = False
        self._physicsTask = None
        self._vfxIvals = []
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
        self._cleanupVfx()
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

    def _cleanupVfx(self):
        for ival in self._vfxIvals:
            ival.finish()
        self._vfxIvals = []

    def setCraneGameState(self, laffBank, cogsDefeated, bestCombo, waveNum, phase):
        prevLaff = self._laffBank
        prevCogs = self._cogsDefeated
        prevPhase = self._phase
        self._laffBank = laffBank
        self._cogsDefeated = cogsDefeated
        self._bestCombo = bestCombo
        self._waveNum = waveNum
        self._phase = phase

        gainedLaff = self._gotInitialState and laffBank > prevLaff
        gainedCog = self._gotInitialState and cogsDefeated > prevCogs
        if self._guiMgr:
            self._guiMgr.setLaffBank(laffBank, pulse=gainedLaff)
            self._guiMgr.setCogsAndWave(cogsDefeated, waveNum, pulse=gainedCog)

        if self._gotInitialState and phase == GameConsts.PhaseOvertime and prevPhase != GameConsts.PhaseOvertime:
            if not self._hurryMusic and self._audioMgr:
                self._hurryMusic = True
                self._audioMgr.playMusic('hurry')
            if self._guiMgr:
                self._guiMgr.setMessageTemporary(
                    TTL.CogdoCraneOvertimeMessage,
                    duration=3.5,
                    color=(1.0, 0.85, 0.15, 1.0),
                )
        self._gotInitialState = True

    def bagExploded(self, bagId, x, y, z):
        if self.cogDefeatSfx:
            base.playSfx(self.cogDefeatSfx)
        if not getattr(self, 'geomRoot', None):
            return
        ring = loader.loadModel('phase_3/models/props/drop_shadow')
        if not ring or ring.isEmpty():
            return
        ring.reparentTo(self.geomRoot)
        ring.setPos(x, y, GameConsts.FloorZ + 0.15)
        ring.setScale(2.0)
        ring.setTransparency(1)
        ring.setDepthWrite(0)
        ring.setColorScale(1.0, 0.72, 0.15, 0.9)
        ival = Sequence(
            Parallel(
                LerpScaleInterval(ring, 0.35, GameConsts.MoneyBagAoeRadius, startScale=2.0, blendType='easeOut'),
                LerpColorScaleInterval(ring, 0.35, VBase4(1.0, 0.9, 0.35, 0.0), startColorScale=VBase4(1.0, 0.72, 0.15, 0.9)),
            ),
            Func(ring.removeNode),
        )
        self._vfxIvals.append(ival)
        ival.start()

    def announceCombo(self, comboCount, laffAwarded, x, y):
        if self._guiMgr and laffAwarded > 0:
            self._guiMgr.showCombo(comboCount, laffAwarded)

    def disruptCrane(self, craneIndex, hDelta):
        crane = self.cranes.get(craneIndex)
        if crane:
            crane.applyDisruption(hDelta)
            if crane.avId == localAvatar.doId and self._guiMgr:
                self._guiMgr.setMessageTemporary(
                    TTL.CogdoCraneCraneDisruptedMessage,
                    duration=2.0,
                    color=(1.0, 0.45, 0.25, 1.0),
                )

    def setBossStatus(self, bossDoId, hp, maxHp, bossState):
        prevState = self._bossState
        self._bossState = bossState
        if self._guiMgr:
            self._guiMgr.setBossStatus(hp, maxHp, bossState)
            if bossState == GameConsts.BossCharging and prevState != GameConsts.BossCharging:
                self._guiMgr.setMessageTemporary(
                    TTL.CogdoCraneBossChargingBanner,
                    duration=3.5,
                    color=(1.0, 0.3, 0.2, 1.0),
                )

    def announceZap(self, craneIndex, avId):
        crane = self.cranes.get(craneIndex)
        if crane:
            crane.playZapEffect()
        if avId == localAvatar.doId and self._guiMgr:
            self._guiMgr.setMessageTemporary(
                TTL.CogdoCraneZapMessage,
                duration=2.0,
                color=(1.0, 0.35, 0.35, 1.0),
            )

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
        self.cogDefeatSfx = loader.loadSfx('phase_5/audio/sfx/AA_drop_safe.ogg')
        self.geomRoot = NodePath('geom')
        self.sceneRoot = self.geomRoot.attachNewNode('sceneRoot')
        self.sceneRoot.setPos(*GameConsts.SceneRootPos)

        self._guiMgr = CogdoCraneGuiManager()
        self._guiMgr.setLaffBank(self._laffBank)
        self._guiMgr.setCogsAndWave(self._cogsDefeated, self._waveNum)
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
        self._cleanupVfx()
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
        elev.setPos(36.5, -158.0, 6.03)
        elev.setHpr(0, 0, 0)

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
            numPlayers = max(1, len(self.getToonIds()))
            target = GameConsts.getTargetLaffBank(self.getDifficulty(), numPlayers)
            score = min(1.0, self._laffBank / float(max(1, target)))
            barrelsEarned = min(GameConsts.TotalBarrels, int(score * (GameConsts.TotalBarrels + 0.5)))
            self._guiMgr.showFinishSummary(
                self._laffBank, self._cogsDefeated, self._bestCombo, barrelsEarned, GameConsts.TotalBarrels
            )

    def exitFinish(self):
        if self._guiMgr:
            self._guiMgr.hideHud()
            self._guiMgr.hideFinishSummary()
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
