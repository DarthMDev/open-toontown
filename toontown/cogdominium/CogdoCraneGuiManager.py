from direct.gui.DirectGui import DGG, DirectFrame, DirectLabel
from direct.interval.IntervalGlobal import Sequence, Parallel, Func, Wait, LerpPosInterval
from panda3d.core import NodePath, TextNode, Vec4
from toontown.toonbase import TTLocalizer, ToontownGlobals, ToontownIntervals
from . import CogdoCraneGameConsts as GameConsts
from . import CogdoGameConsts
from .CogdoGameMessageDisplay import CogdoGameMessageDisplay

BARREL_ICON_SCALE = 0.042
MONEY_ICON_SCALE = 0.11


class CogdoCraneGuiManager:
    """Manages HUD widgets and banner messages for the Crane Cogdo game."""

    def __init__(self):
        self.root = NodePath('CogdoCraneGui')
        self.root.reparentTo(aspect2d)
        self._initBarrelsCounter()
        self._initCogsPanel()
        self._initMessageDisplay()

    def _initBarrelsCounter(self):
        self._barrelsFrame = DirectFrame(
            parent=base.a2dBottomLeft,
            relief=None,
            pos=(0.40, 0, 0.14),
            state=DGG.NORMAL,
            sortOrder=DGG.BACKGROUND_SORT_INDEX,
        )
        self._barrelIcon = loader.loadModel('phase_5/models/cogdominium/tt_m_ara_cbr_laughBarrel')
        self._barrelIcon.reparentTo(self._barrelsFrame)
        self._barrelIcon.setPos(0, 0, -0.055)
        self._barrelIcon.setHpr(20, 15, 0)
        self._barrelIcon.setScale(BARREL_ICON_SCALE)
        self._barrelIcon.setDepthTest(1)
        self._barrelIcon.setDepthWrite(1)

        self._barrelsTitle = DirectLabel(
            parent=self._barrelsFrame,
            relief=None,
            pos=(0.085, 0, 0.065),
            scale=0.045,
            text=TTLocalizer.CogdoCraneBarrelsGuiTitle,
            text_fg=(1, 1, 1, 1),
            text_shadow=(0.15, 0.15, 0.15, 1),
            text_align=TextNode.ALeft,
            text_font=ToontownGlobals.getSuitFont(),
        )
        self._barrelsCountLabel = DirectLabel(
            parent=self._barrelsFrame,
            relief=None,
            pos=(0.085, 0, -0.025),
            scale=CogdoGameConsts.MemoGuiTextScale,
            text='%d / %d' % (GameConsts.TotalBarrels, GameConsts.TotalBarrels),
            text_fg=CogdoGameConsts.MemoGuiTextColor,
            text_shadow=(0.2, 0.2, 0.2, 1),
            text_align=TextNode.ALeft,
            text_font=ToontownGlobals.getToonFont(),
        )
        self._barrelsFrame.hide()

    def _initCogsPanel(self):
        self._cogsPanel = DirectFrame(
            parent=self.root,
            relief=None,
            image=DGG.getDefaultDialogGeom(),
            image_color=(0.76, 0.86, 0.78, 0.92),
            image_scale=(0.68, 1.0, 0.24),
            pos=(0, 0, -0.85),
            sortOrder=DGG.BACKGROUND_SORT_INDEX,
        )
        icons = loader.loadModel('phase_3/models/gui/cog_icons')
        self._moneyIcon = icons.find('**/MoneyIcon').copyTo(self._cogsPanel)
        self._moneyIcon.setPos(-0.21, 0, 0.0)
        self._moneyIcon.setScale(MONEY_ICON_SCALE)
        icons.removeNode()

        self._cogsTitle = DirectLabel(
            parent=self._cogsPanel,
            relief=None,
            pos=(0.05, 0, 0.045),
            scale=0.048,
            text=TTLocalizer.CogdoCraneCogsGuiTitle,
            text_fg=(0.12, 0.22, 0.15, 1),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getSuitFont(),
        )
        self._cogsCountLabel = DirectLabel(
            parent=self._cogsPanel,
            relief=None,
            pos=(0.05, 0, -0.065),
            scale=0.095,
            text='0 / 8',
            text_fg=(0.1, 0.35, 0.15, 1),
            text_shadow=(1, 1, 1, 0.6),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getToonFont(),
        )
        self._cogsPanel.hide()

    def _initMessageDisplay(self):
        self.messageDisplay = CogdoGameMessageDisplay(
            'CogdoCraneMessageDisplay',
            self.root,
            pos=(0.0, 0.0, -0.45),
        )

    def _presentFrame(self, frame, name, parent, startPos):
        endPos = frame.getPos()
        frame.setPos(parent, *startPos)
        ToontownIntervals.start(
            Sequence(
                Func(frame.show),
                ToontownIntervals.getPulseIval(frame, '', 1.25, duration=0.2, scale=frame.getScale()),
                Wait(0.35),
                LerpPosInterval(frame, 0.75, endPos, blendType='easeInOut'),
                name=name,
                autoFinish=1,
            )
        )

    def showHud(self):
        self._presentFrame(self._barrelsFrame, 'crane_present_barrels', base.a2dBottomLeft, (0, 0, -0.25))
        self._presentFrame(self._cogsPanel, 'crane_present_cogs', aspect2d, (0, 0, -0.25))
        self.setMessageTemporary(TTLocalizer.CogdoCraneIntroMessage, duration=4.0)

    def hideHud(self):
        self._barrelsFrame.hide()
        self._cogsPanel.hide()

    def setBarrels(self, barrelsLeft, totalBarrels, pulse=False):
        self._barrelsCountLabel['text'] = '%d / %d' % (barrelsLeft, totalBarrels)
        if barrelsLeft <= 2:
            self._barrelsCountLabel['text_fg'] = (1.0, 0.25, 0.25, 1.0)
        elif barrelsLeft <= 4:
            self._barrelsCountLabel['text_fg'] = (1.0, 0.75, 0.15, 1.0)
        else:
            self._barrelsCountLabel['text_fg'] = CogdoGameConsts.MemoGuiTextColor
        self._barrelsCountLabel.setText()
        if pulse:
            ToontownIntervals.cleanup('crane_barrel_pulse')
            ToontownIntervals.start(
                Parallel(
                    ToontownIntervals.getPulseIval(
                        self._barrelIcon, 'crane_barrel_pulse', 1.45, duration=0.2, scale=BARREL_ICON_SCALE
                    ),
                    Sequence(
                        self._barrelsFrame.colorScaleInterval(0.15, Vec4(1.0, 0.3, 0.3, 1.0)),
                        self._barrelsFrame.colorScaleInterval(0.25, Vec4(1.0, 1.0, 1.0, 1.0)),
                    ),
                    name='crane_barrel_pulse',
                )
            )

    def setCogs(self, cogsDefeated, cogTarget, pulse=False):
        self._cogsCountLabel['text'] = '%d / %d' % (cogsDefeated, cogTarget)
        self._cogsCountLabel.setText()
        if pulse:
            ToontownIntervals.cleanup('crane_cog_pulse')
            ToontownIntervals.start(
                ToontownIntervals.getPulseIval(
                    self._moneyIcon, 'crane_cog_pulse', 1.45, duration=0.2, scale=MONEY_ICON_SCALE
                )
            )

    def setMessage(self, text, color=None, transition='fade'):
        self.messageDisplay.updateMessage(text, color, transition)

    def setMessageTemporary(self, text, duration=3.0, color=None):
        self.messageDisplay.showMessageTemporarily(text, duration, color)

    def clearMessage(self):
        self.messageDisplay.updateMessage('')

    def showResult(self, won):
        if won:
            self.setMessage(
                TTLocalizer.CogdoCraneWinMessage,
                color=(0.3, 1.0, 0.4, 1.0),
                transition='blink',
            )
        else:
            self.setMessage(
                TTLocalizer.CogdoCraneLoseMessage,
                color=(1.0, 0.25, 0.25, 1.0),
                transition='blink',
            )

    def destroy(self):
        ToontownIntervals.cleanup('crane_present_barrels')
        ToontownIntervals.cleanup('crane_present_cogs')
        ToontownIntervals.cleanup('crane_barrel_pulse')
        ToontownIntervals.cleanup('crane_cog_pulse')
        if self.messageDisplay:
            self.messageDisplay.destroy()
            self.messageDisplay = None
        if self._barrelIcon:
            self._barrelIcon.removeNode()
            self._barrelIcon = None
        if self._barrelsFrame:
            self._barrelsFrame.destroy()
            self._barrelsFrame = None
        if self._moneyIcon:
            self._moneyIcon.removeNode()
            self._moneyIcon = None
        if self._cogsPanel:
            self._cogsPanel.destroy()
            self._cogsPanel = None
        if self.root:
            self.root.removeNode()
            self.root = None
