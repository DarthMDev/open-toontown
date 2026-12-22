import traceback

from direct.directnotify import DirectNotifyGlobal
from direct.gui.DirectGui import DirectFrame, DirectLabel
from panda3d.core import CharacterJointEffect, TextNode

from toontown.toonbase import TTLocalizer, ToontownGlobals


class TownBattleCogPanel(DirectFrame):
    """A battle status panel with the same health light as the Cog's suit."""
    notify = DirectNotifyGlobal.directNotify.newCategory('TownBattleCogPanel')

    def __init__(self):
        gui = loader.loadModel('phase_3.5/models/gui/battle_gui')
        DirectFrame.__init__(self, relief=None,
                             image=gui.find('**/ToonBtl_Status_BG'),
                             image_scale=(1, 1, 1.3),
                             image_color=(0.7, 0.75, 0.85, 0.9), scale=0.8)
        self.initialiseoptions(TownBattleCogPanel)
        gui.removeNode()
        self.cog = None
        self.updateTask = None
        self.lastValues = None
        self.head = self.attachNewNode('cog-head')
        self.head.setPos(0.11, 0, 0.065)
        font = ToontownGlobals.getToonFont()
        self.nameLabel = DirectLabel(parent=self, relief=None, text='',
                                     text_font=font, text_scale=0.039,
                                     text_wordwrap=4.6, pos=(-0.075, 0, 0.085))
        self.levelLabel = DirectLabel(parent=self, relief=None, text='',
                                      text_font=font, text_scale=0.045,
                                      pos=(0, 0, -0.052))
        self.healthLabel = DirectLabel(parent=self, relief=None, text='',
                                       text_font=font, text_scale=0.05,
                                       text_align=TextNode.ACenter,
                                       pos=(0.025, 0, -0.115))
        matchingGui = loader.loadModel('phase_3.5/models/gui/matching_game_gui')
        self.healthLight = matchingGui.find('**/minnieCircle').copyTo(self)
        self.healthLight.setScale(0.19)
        self.healthLight.setPos(-0.12, 0, -0.098)
        matchingGui.removeNode()
        self.hide()

    def setCog(self, cog):
        self.cog = cog
        self.lastValues = None
        self.head.getChildren().detach()
        if cog is None:
            self.hide()
        else:
            try:
                self.__makeHead()
            except Exception:
                self.head.getChildren().detach()
                self.notify.warning('Failed to build head for cog %s\n%s' % (
                    cog, traceback.format_exc()))
            self.refresh()

    def __makeHead(self):
        # Reuse SuitAvatarPanel's head geometry, including variant textures.
        model = self.head.attachNewNode('head-model')
        parts = self.cog.headParts
        if getattr(self.cog, 'isSkeleton', False):
            skeletonHead = self.cog.find('**/to_head')
            if skeletonHead.isEmpty():
                skeletonHead = self.cog.find('**/joint_head')
            # The type B skull is skinned into the body, so its head joint only
            # contains small detail pieces. Use the stock type A skull instead.
            if self.cog.style.body == 'b':
                skeletonModel = loader.loadModel('phase_5/models/char/cogA_robot-zero')
                skeletonHead = skeletonModel.find('**/to_head')
            if not skeletonHead.isEmpty():
                parts = [skeletonHead]
        for part in parts:
            copy = part.copyTo(model)
            copy.clearEffect(CharacterJointEffect.getClassType())
            copy.setDepthTest(True)
            copy.setDepthWrite(True)
        model.setH(180)
        bounds = model.getTightBounds(self.head)
        if bounds is None:
            return
        lower, upper = bounds
        size = upper - lower
        scale = min(0.105 / max(size.x, 0.001), 0.1 / max(size.z, 0.001))
        center = (lower + upper) * 0.5
        model.setScale(scale)
        model.setPos(-center.x * scale, -center.y * scale, -center.z * scale)

    def refresh(self):
        if self.cog is None:
            return
        level = str(self.cog.getActualLevel())
        if self.cog.getSkeleRevives() > 0:
            level += TTLocalizer.SkeleRevivePostFix
        values = (self.cog.getName(), level, max(0, self.cog.getHP()), self.cog.maxHP)
        if values != self.lastValues:
            name, level, hp, maxHp = values
            self.nameLabel['text'] = name
            text = self.nameLabel.component('text0').textNode
            self.nameLabel['text_scale'] = min(0.039,
                                               0.18 / max(text.getWidth(), 0.001),
                                               0.078 / max(text.getHeight(), 0.001))
            self.levelLabel['text'] = TTLocalizer.AvatarPanelCogLevel % level
            self.healthLabel['text'] = TTLocalizer.TownBattleHealthText % {
                'hitPoints': hp, 'maxHit': maxHp}
            self.lastValues = values
        # Copy the live suit light, including its red/gray low-health blink.
        if self.cog.healthBar and not self.cog.healthBar.isEmpty():
            if self.cog.healthBar.hasColor():
                color = self.cog.healthBar.getColor()
            else:
                # generateHealthBar flattens the initial green into its geometry.
                color = self.cog.healthColors[0]
            self.healthLight.setColor(color)

    def show(self):
        if self.cog is None:
            return
        self.refresh()
        DirectFrame.show(self)
        if self.updateTask is None:
            self.updateTask = taskMgr.add(self.__update, self.guiId + '-cog-health')

    def __update(self, task):
        self.refresh()
        return task.cont

    def hide(self):
        if self.updateTask is not None:
            taskMgr.remove(self.updateTask)
            self.updateTask = None
        DirectFrame.hide(self)

    def cleanup(self):
        self.setCog(None)
        DirectFrame.destroy(self)
