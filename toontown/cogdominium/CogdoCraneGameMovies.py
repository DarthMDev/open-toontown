from panda3d.core import Plane, PlaneNode, Point3
from direct.interval.FunctionInterval import Func, Wait
from direct.interval.MetaInterval import Parallel, Sequence
from direct.showbase.RandomNumGen import RandomNumGen
from toontown.suit import Suit, SuitDNA
from toontown.toon import Toon, ToonDNA
from toontown.toonbase import TTLocalizer
from . import CogdoCraneGameConsts as GameConsts
from . import CogdoUtil
from .CogdoUtil import CogdoGameMovie


class CogdoCraneGameIntro(CogdoGameMovie):
    """ Cogdo intro cutscene with Money Bags and the Resistance Ranger."""

    def __init__(self, sceneRoot, rngSeed):
        CogdoGameMovie.__init__(self)
        self._sceneRoot = sceneRoot
        self._rng = RandomNumGen(rngSeed)
        self._lookAtTarget = None
        self.toonHead = None
        self.cogHead = None
        self._clipPlane = None
        self._toonDialogueSfx = None
        self._cogDialogueSfx = None

    def _getRandomLine(self, lineList):
        return CogdoUtil.getRandomDialogueLine(lineList, self._rng)

    def makeSuit(self, suitType):
        suit = Suit.Suit()
        dna = SuitDNA.SuitDNA()
        dna.newSuit(suitType)
        suit.setStyle(dna)
        suit.isDisguised = 1
        suit.generateSuit()
        suit.setScale(1, 1, 2)
        suit.setPos(0, 0, -4.4)
        suit.reparentTo(self.toonHead)
        for part in suit.getHeadParts():
            part.hide()

    def displayLine(self, who, text):
        self._dialogueLabel.node().setText(text)
        self._dialogueLabel.setPos(0.32, 0, -0.73)
        if who == 'toon':
            self.toonHead.reparentTo(aspect2d)
            self.cogHead.reparentTo(hidden)
            if self._toonDialogueSfx:
                self._toonDialogueSfx.play()
            self.toonHead.setClipPlane(self._clipPlane)
        else:
            self.toonHead.reparentTo(hidden)
            self.cogHead.reparentTo(aspect2d)
            if self._cogDialogueSfx:
                self._cogDialogueSfx.play()
            self.cogHead.setClipPlane(self._clipPlane)

    def load(self):
        CogdoGameMovie.load(self)

        self.toonDNA = ToonDNA.ToonDNA()
        self.toonDNA.newToonFromProperties('dss', 'ss', 'm', 'm', 2, 0, 2, 2, 1, 8, 1, 8, 1, 14)
        self.toonHead = Toon.Toon()
        self.toonHead.setDNA(self.toonDNA)
        self.makeSuit('sc')
        self.toonHead.getGeomNode().setDepthWrite(1)
        self.toonHead.getGeomNode().setDepthTest(1)
        self.toonHead.loop('neutral')
        self.toonHead.setPosHprScale(-0.73, 0, -1.27, 180, 0, 0, 0.18, 0.18, 0.18)
        self.toonHead.reparentTo(hidden)
        self.toonHead.startBlink()

        self.cogHead = Suit.Suit()
        self.cogDNA = SuitDNA.SuitDNA()
        self.cogDNA.newSuit('mb')
        self.cogHead.setDNA(self.cogDNA)
        self.cogHead.getGeomNode().setDepthWrite(1)
        self.cogHead.getGeomNode().setDepthTest(1)
        self.cogHead.loop('neutral')
        self.cogHead.setPosHprScale(-0.73, 0, -1.52, 180, 0, 0, 0.14, 0.14, 0.14)
        self.cogHead.reparentTo(hidden)

        self._clipPlane = aspect2d.attachNewNode(PlaneNode('clip'))
        self._clipPlane.node().setPlane(Plane(0, 0, 1, 0))
        self._clipPlane.setPos(-0.73, 0, -0.829)

        self._toonDialogueSfx = loader.loadSfx('phase_3.5/audio/dial/AV_dog_long.ogg')
        self._cogDialogueSfx = loader.loadSfx('phase_3.5/audio/dial/COG_VO_statement.ogg')

        center = Point3(*GameConsts.SceneRootPos)
        self._lookAtTarget = Point3(center.x, center.y, center.z + 3.5)
        dialogue = TTLocalizer.CogdoCraneIntroMovieDialogue
        waitDur = GameConsts.IntroDurationSeconds / float(len(dialogue))

        def start():
            camera.wrtReparentTo(render)
            self._startUpdateTask()

        def end():
            self._stopUpdateTask()

        camSweep1 = camera.posInterval(
            waitDur,
            Point3(center.x - 14, center.y - 18, 16),
            startPos=Point3(center.x - 24, center.y - 28, 22),
            blendType='easeInOut',
        )
        camSweep2 = camera.posInterval(
            waitDur,
            Point3(center.x + 24, center.y + 18, 26),
            startPos=Point3(center.x + 26, center.y - 26, 28),
            blendType='easeInOut',
        )
        camSweep3 = camera.posInterval(
            waitDur,
            Point3(center.x - 10, center.y - 36, 30),
            startPos=Point3(center.x, center.y - 42, 34),
            blendType='easeInOut',
        )

        self._ival = Sequence(
            Func(start),
            Parallel(
                Sequence(camSweep1, camSweep2, camSweep3),
                Sequence(
                    Func(self.displayLine, 'cog', self._getRandomLine(dialogue[0])),
                    Wait(waitDur),
                    Func(self.displayLine, 'toon', self._getRandomLine(dialogue[1])),
                    Wait(waitDur),
                    Func(self.displayLine, 'cog', self._getRandomLine(dialogue[2])),
                    Wait(waitDur),
                ),
            ),
            Func(end),
        )

    def _updateTask(self, task):
        if self._lookAtTarget is not None:
            camera.lookAt(self._lookAtTarget)
        return task.cont

    def end(self):
        self._stopUpdateTask()
        if self._ival is not None:
            self._ival.finish()

    def unload(self):
        self.end()
        CogdoGameMovie.unload(self)
        self._toonDialogueSfx = None
        self._cogDialogueSfx = None
        if self.toonHead is not None:
            self.toonHead.stopBlink()
            self.toonHead.stop()
            self.toonHead.removeNode()
            self.toonHead.delete()
            self.toonHead = None
        if self.cogHead is not None:
            self.cogHead.stop()
            self.cogHead.removeNode()
            self.cogHead.delete()
            self.cogHead = None
        if self._clipPlane is not None:
            self._clipPlane.removeNode()
            self._clipPlane = None
        self._sceneRoot = None
