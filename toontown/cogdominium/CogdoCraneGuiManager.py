from direct.gui.DirectGui import DGG, DirectFrame, DirectLabel
from direct.interval.IntervalGlobal import Sequence, Parallel, Func, Wait, LerpPosInterval, LerpScaleInterval
from panda3d.core import NodePath, TextNode, Vec4
from toontown.toonbase import TTLocalizer, ToontownGlobals, ToontownIntervals
from . import CogdoCraneGameConsts as GameConsts
from . import CogdoGameConsts
from .CogdoGameMessageDisplay import CogdoGameMessageDisplay

BARREL_ICON_SCALE = 0.042
MONEY_ICON_SCALE = 0.11
BOSS_ICON_SCALE = 0.095


class CogdoCraneGuiManager:
    """Manages HUD widgets, Boss HP bar, combo popups, and end-game tally for the Crane Cogdo game."""

    def __init__(self):
        self.root = NodePath('CogdoCraneGui')
        self.root.reparentTo(aspect2d)
        self._comboIval = None
        self._summaryPanel = None
        self._initLaffBank()
        self._initCogsPanel()
        self._initBossPanel()
        self._initComboLabel()
        self._initMessageDisplay()

    def _initLaffBank(self):
        self._laffFrame = DirectFrame(
            parent=base.a2dBottomLeft,
            relief=None,
            pos=(0.38, 0, 0.14),
            state=DGG.NORMAL,
            sortOrder=DGG.BACKGROUND_SORT_INDEX,
        )
        self._barrelIcon = loader.loadModel('phase_5/models/cogdominium/tt_m_ara_cbr_laughBarrel')
        self._barrelIcon.reparentTo(self._laffFrame)
        self._barrelIcon.setPos(0, 0, -0.055)
        self._barrelIcon.setHpr(20, 15, 0)
        self._barrelIcon.setScale(BARREL_ICON_SCALE)
        self._barrelIcon.setDepthTest(1)
        self._barrelIcon.setDepthWrite(1)

        self._laffTitle = DirectLabel(
            parent=self._laffFrame,
            relief=None,
            pos=(0.085, 0, 0.065),
            scale=0.045,
            text=TTLocalizer.CogdoCraneLaffBankTitle,
            text_fg=(1, 1, 1, 1),
            text_shadow=(0.15, 0.15, 0.15, 1),
            text_align=TextNode.ALeft,
            text_font=ToontownGlobals.getSuitFont(),
        )
        self._laffCountLabel = DirectLabel(
            parent=self._laffFrame,
            relief=None,
            pos=(0.085, 0, -0.025),
            scale=CogdoGameConsts.MemoGuiTextScale,
            text='0',
            text_fg=CogdoGameConsts.MemoGuiTextColor,
            text_shadow=(0.2, 0.2, 0.2, 1),
            text_align=TextNode.ALeft,
            text_font=ToontownGlobals.getToonFont(),
        )
        self._laffFrame.hide()

    def _initCogsPanel(self):
        self._cogsPanel = DirectFrame(
            parent=self.root,
            relief=None,
            image=DGG.getDefaultDialogGeom(),
            image_color=(0.76, 0.86, 0.78, 0.92),
            image_scale=(0.74, 1.0, 0.26),
            pos=(0, 0, -0.84),
            sortOrder=DGG.BACKGROUND_SORT_INDEX,
        )
        icons = loader.loadModel('phase_3/models/gui/cog_icons')
        self._moneyIcon = icons.find('**/MoneyIcon').copyTo(self._cogsPanel)
        self._moneyIcon.setPos(-0.23, 0, 0.0)
        self._moneyIcon.setScale(MONEY_ICON_SCALE)
        icons.removeNode()

        self._cogsTitle = DirectLabel(
            parent=self._cogsPanel,
            relief=None,
            pos=(0.06, 0, 0.055),
            scale=0.045,
            text=TTLocalizer.CogdoCraneCogsGuiTitle,
            text_fg=(0.12, 0.22, 0.15, 1),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getSuitFont(),
        )
        self._cogsCountLabel = DirectLabel(
            parent=self._cogsPanel,
            relief=None,
            pos=(0.06, 0, -0.04),
            scale=0.085,
            text='0',
            text_fg=(0.1, 0.35, 0.15, 1),
            text_shadow=(1, 1, 1, 0.6),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getToonFont(),
        )
        self._waveLabel = DirectLabel(
            parent=self._cogsPanel,
            relief=None,
            pos=(0.06, 0, -0.105),
            scale=0.036,
            text='Wave 1',
            text_fg=(0.18, 0.32, 0.22, 1),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getSuitFont(),
        )
        self._cogsPanel.hide()

    def _initBossPanel(self):
        self._bossPanel = DirectFrame(
            parent=base.a2dTopCenter,
            relief=None,
            image=DGG.getDefaultDialogGeom(),
            image_color=(0.78, 0.85, 0.78, 0.92),
            image_scale=(0.74, 1.0, 0.20),
            pos=(0, 0, -0.12),
            sortOrder=DGG.BACKGROUND_SORT_INDEX,
        )
        icons = loader.loadModel('phase_3/models/gui/cog_icons')
        self._bossIcon = icons.find('**/MoneyIcon').copyTo(self._bossPanel)
        self._bossIcon.setPos(-0.25, 0, 0.0)
        self._bossIcon.setScale(BOSS_ICON_SCALE)
        icons.removeNode()

        self._bossTitle = DirectLabel(
            parent=self._bossPanel,
            relief=None,
            pos=(0.05, 0, 0.025),
            scale=0.044,
            text=TTLocalizer.CogdoCraneBossGuiTitle,
            text_fg=(0.12, 0.20, 0.14, 1),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getSuitFont(),
        )
        self._bossHpLabel = DirectLabel(
            parent=self._bossPanel,
            relief=None,
            pos=(0.05, 0, -0.055),
            scale=0.055,
            text='HP: 3 / 3',
            text_fg=(0.12, 0.40, 0.18, 1),
            text_align=TextNode.ACenter,
            text_font=ToontownGlobals.getToonFont(),
        )
        self._bossPanel.hide()

    def _initComboLabel(self):
        self._comboLabel = DirectLabel(
            parent=base.a2dBottomLeft,
            relief=None,
            pos=(0.48, 0, 0.29),
            scale=0.065,
            text='',
            text_fg=(1.0, 0.9, 0.2, 1.0),
            text_shadow=(0.1, 0.1, 0.1, 1.0),
            text_align=TextNode.ALeft,
            text_font=ToontownGlobals.getToonFont(),
        )
        self._comboLabel.hide()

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
        self._presentFrame(self._laffFrame, 'crane_present_laff', base.a2dBottomLeft, (0, 0, -0.25))
        self._presentFrame(self._cogsPanel, 'crane_present_cogs', aspect2d, (0, 0, -0.25))
        self.setMessageTemporary(TTLocalizer.CogdoCraneIntroMessage, duration=4.5)

    def hideHud(self):
        self._laffFrame.hide()
        self._cogsPanel.hide()
        self._bossPanel.hide()
        self._comboLabel.hide()

    def setLaffBank(self, laffBank, pulse=False):
        self._laffCountLabel['text'] = str(laffBank)
        self._laffCountLabel.setText()
        if pulse:
            ToontownIntervals.cleanup('crane_laff_pulse')
            ToontownIntervals.start(
                ToontownIntervals.getPulseIval(
                    self._barrelIcon, 'crane_laff_pulse', 1.45, duration=0.2, scale=BARREL_ICON_SCALE
                )
            )

    def setCogsAndWave(self, cogsDefeated, waveNum, pulse=False):
        self._cogsCountLabel['text'] = str(cogsDefeated)
        self._cogsCountLabel.setText()
        self._waveLabel['text'] = 'Wave %d' % max(1, waveNum)
        self._waveLabel.setText()
        if pulse:
            ToontownIntervals.cleanup('crane_cog_pulse')
            ToontownIntervals.start(
                ToontownIntervals.getPulseIval(
                    self._moneyIcon, 'crane_cog_pulse', 1.45, duration=0.2, scale=MONEY_ICON_SCALE
                )
            )

    def setBossStatus(self, hp, maxHp, bossState):
        if bossState in (GameConsts.BossIdle, GameConsts.BossCharging) and maxHp > 0:
            self._bossHpLabel['text'] = 'HP: %d / %d' % (hp, maxHp)
            if bossState == GameConsts.BossCharging:
                self._bossPanel['image_color'] = (0.95, 0.65, 0.55, 0.95)
                self._bossHpLabel['text_fg'] = (0.75, 0.08, 0.08, 1)
            else:
                self._bossPanel['image_color'] = (0.78, 0.85, 0.78, 0.92)
                self._bossHpLabel['text_fg'] = (0.12, 0.40, 0.18, 1)
            self._bossHpLabel.setText()
            self._bossPanel.show()
        else:
            self._bossPanel.hide()

    def showCombo(self, comboCount, laffAwarded):
        if self._comboIval:
            self._comboIval.finish()
        if comboCount > 1:
            self._comboLabel['text'] = '%dx COMBO! +%d LAFF' % (comboCount, laffAwarded)
            self._comboLabel['text_fg'] = (1.0, 0.88, 0.15, 1.0)
        else:
            self._comboLabel['text'] = '+%d LAFF' % laffAwarded
            self._comboLabel['text_fg'] = (0.45, 1.0, 0.45, 1.0)
        self._comboLabel.setText()
        self._comboLabel.setPos(0.48, 0, 0.29)
        self._comboLabel.setAlphaScale(1.0)
        self._comboIval = Sequence(
            Func(self._comboLabel.show),
            Parallel(
                LerpPosInterval(self._comboLabel, 0.9, (0.48, 0, 0.40), startPos=(0.48, 0, 0.29), blendType='easeOut'),
                LerpScaleInterval(self._comboLabel, 0.2, 0.078, startScale=0.05),
            ),
            Wait(0.35),
            Func(self._comboLabel.hide),
        )
        self._comboIval.start()

    def showFinishSummary(self, laffBank, cogsDefeated, bestCombo, barrelsEarned, totalBarrels):
        self.hideFinishSummary()
        self._summaryPanel = DirectFrame(
            parent=self.root,
            relief=None,
            image=DGG.getDefaultDialogGeom(),
            image_color=(0.82, 0.92, 0.84, 0.96),
            image_scale=(1.25, 1.0, 0.76),
            pos=(0, 0, 0.05),
        )
        DirectLabel(
            parent=self._summaryPanel,
            relief=None,
            pos=(0, 0, 0.26),
            scale=0.075,
            text=TTLocalizer.CogdoCraneFinishTitle,
            text_fg=(0.1, 0.35, 0.14, 1),
            text_font=ToontownGlobals.getToonFont(),
        )
        DirectLabel(
            parent=self._summaryPanel,
            relief=None,
            pos=(0, 0, -0.02),
            scale=0.055,
            text=TTLocalizer.CogdoCraneFinishSummary % (laffBank, cogsDefeated, max(1, bestCombo), barrelsEarned, totalBarrels),
            text_fg=(0.15, 0.22, 0.17, 1),
            text_font=ToontownGlobals.getInterfaceFont(),
        )

    def hideFinishSummary(self):
        if self._summaryPanel:
            self._summaryPanel.destroy()
            self._summaryPanel = None

    def setMessage(self, text, color=None, transition='fade'):
        self.messageDisplay.updateMessage(text, color, transition)

    def setMessageTemporary(self, text, duration=3.0, color=None):
        self.messageDisplay.showMessageTemporarily(text, duration, color)

    def clearMessage(self):
        self.messageDisplay.updateMessage('')

    def destroy(self):
        ToontownIntervals.cleanup('crane_present_laff')
        ToontownIntervals.cleanup('crane_present_cogs')
        ToontownIntervals.cleanup('crane_laff_pulse')
        ToontownIntervals.cleanup('crane_cog_pulse')
        if self._comboIval:
            self._comboIval.finish()
            self._comboIval = None
        self.hideFinishSummary()
        if self.messageDisplay:
            self.messageDisplay.destroy()
            self.messageDisplay = None
        if self._barrelIcon:
            self._barrelIcon.removeNode()
            self._barrelIcon = None
        if self._laffFrame:
            self._laffFrame.destroy()
            self._laffFrame = None
        if self._moneyIcon:
            self._moneyIcon.removeNode()
            self._moneyIcon = None
        if self._cogsPanel:
            self._cogsPanel.destroy()
            self._cogsPanel = None
        if self._bossIcon:
            self._bossIcon.removeNode()
            self._bossIcon = None
        if self._bossPanel:
            self._bossPanel.destroy()
            self._bossPanel = None
        if self._comboLabel:
            self._comboLabel.destroy()
            self._comboLabel = None
        if self.root:
            self.root.removeNode()
            self.root = None
