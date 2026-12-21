from panda3d.core import NodePath, Point3, Plane, PlaneNode, TextNode
from direct.directnotify import DirectNotifyGlobal
from direct.interval.FunctionInterval import Func, Wait
from direct.interval.MetaInterval import Sequence
from direct.gui.DirectGui import DirectFrame, DirectLabel
from toontown.toonbase.ToontownGlobals import getSignFont
from toontown.toonbase import TTLocalizer
from toontown.suit import Suit, SuitDNA
from toontown.toon import Toon, ToonDNA
from .CogdoUtil import CogdoGameMovie
from . import CogdoBarrelRoomConsts


class CogdoBarrelRoomIntro(CogdoGameMovie):
    notify = DirectNotifyGlobal.directNotify.newCategory('CogdoBarrelRoomIntro')

    def __init__(self):
        CogdoGameMovie.__init__(self)
        self._toonDialogueSfx = None
        self.toonHead = None
        self.frame = None
        self.bg = None
        self.chatBubble = None
        self.clipPlane = None
        self.suit = None

    def displayLine(self, text):
        self.notify.debug('displayLine')
        self._dialogueLabel.node().setText(text)
        self._dialogueLabel.setPos(0.32, 0, -0.72)
        self.toonHead.reparentTo(aspect2d)
        self._toonDialogueSfx.play()
        self.toonHead.setClipPlane(self.clipPlane)
        # the browser's graphics layer has no clip planes: also cut at the same line with a scissor box
        self.toonHead.setScissor(self.clipPlane, Point3(-50, -50, 0), Point3(50, 50, 50))

    def makeSuit(self, suitType):
        self.notify.debug('makeSuit()')
        suit = Suit.Suit()
        dna = SuitDNA.SuitDNA()
        dna.newSuit(suitType)
        suit.setStyle(dna)
        suit.isDisguised = 1
        suit.generateSuit()
        suit.setScale(1, 1, 2)
        suit.setPos(0, 0, -4.4)
        suit.reparentTo(self.toonHead)
        self.suit = suit
        suit.loop('neutral')
        for part in suit.getHeadParts():
            part.hide()

    def load(self):
        self.notify.debug('load()')
        CogdoGameMovie.load(self)
        backgroundGui = loader.loadModel('phase_5/models/cogdominium/tt_m_gui_csa_flyThru')
        self.bg = backgroundGui.find('**/background')
        self.chatBubble = backgroundGui.find('**/chatBubble')
        self.chatBubble.setScale(6.5, 6.5, 7.3)
        self.chatBubble.setPos(0.32, 0, -0.78)
        self.bg.setScale(5.2)
        self.bg.setPos(0.14, 0, -0.6667)
        self.bg.reparentTo(aspect2d)
        self.chatBubble.reparentTo(aspect2d)
        self.frame = DirectFrame(geom=self.bg, relief=None, pos=(0.2, 0, -0.6667))
        self.bg.wrtReparentTo(self.frame)
        self.gameTitleText = DirectLabel(
            parent=self.frame,
            text=TTLocalizer.CogdoBarrelRoomTitle,
            scale=TTLocalizer.MRPgameTitleText * 0.8,
            text_align=TextNode.ACenter,
            text_font=getSignFont(),
            text_fg=(1.0, 0.33, 0.33, 1.0),
            pos=TTLocalizer.MRgameTitleTextPos,
            relief=None,
        )
        self.chatBubble.wrtReparentTo(self.frame)
        self.frame.hide()
        backgroundGui.removeNode()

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

        self.clipPlane = self.toonHead.attachNewNode(PlaneNode('clip'))
        self.clipPlane.node().setPlane(Plane(0, 0, 1, 0))
        self.clipPlane.setPos(0, 0, 2.45)

        self._toonDialogueSfx = loader.loadSfx('phase_3.5/audio/dial/AV_dog_long.ogg')
        dialogue = TTLocalizer.CogdoBarrelIntroMovieDialogue

        def start():
            self.frame.show()
            base.setCellsAvailable(base.bottomCells + base.leftCells + base.rightCells, 0)

        def end():
            self._dialogueLabel.reparentTo(hidden)
            self.toonHead.reparentTo(hidden)
            self.frame.hide()
            base.setCellsAvailable(base.bottomCells + base.leftCells + base.rightCells, 1)
            self._stopUpdateTask()

        self._ival = Sequence(
            Func(start),
            Func(self.displayLine, dialogue),
            Wait(CogdoBarrelRoomConsts.BarrelRoomIntroTimeout),
            Func(end),
        )
        self._startUpdateTask()

    def _updateTask(self, task):
        return task.cont

    def unload(self):
        self._stopUpdateTask()
        if self._ival is not None and self._ival.isPlaying():
            self._ival.finish()
        if self.frame:
            self.frame.destroy()
            self.frame = None
        if self.bg:
            self.bg.removeNode()
            self.bg = None
        if self.chatBubble:
            self.chatBubble.removeNode()
            self.chatBubble = None
        if self.suit:
            self.suit.delete()
            self.suit = None
        if self.toonHead:
            self.toonHead.clearClipPlane()
            self.toonHead.clearScissor()
            if self.clipPlane:
                self.clipPlane.removeNode()
            self.toonHead.stopBlink()
            self.toonHead.stop()
            self.toonHead.delete()
            self.toonHead = None
        self.clipPlane = None
        self._toonDialogueSfx = None
        if hasattr(self, 'toonDNA'):
            del self.toonDNA
        if hasattr(self, '_dialogueLabel'):
            CogdoGameMovie.unload(self)
