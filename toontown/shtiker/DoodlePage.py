from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame, DirectLabel, DirectWaitBar
from panda3d.core import TextNode
from toontown.ai.HollyJollyGlobals import ELF, REINDEER
from toontown.makeatoon.MakeAToonGlobals import (
    halfButtonHoverScale, halfButtonInvertHoverScale, halfButtonInvertScale, halfButtonScale,
)
from toontown.pets import DoodlePageData, PetTricks
from toontown.shtiker.DoodleShowcase import DoodleShowcase, addMeadow
from toontown.shtiker.ShtikerPage import ShtikerPage
from toontown.toonbase import TTLocalizer


class DoodlePage(ShtikerPage):
    looks = (0, ELF, REINDEER)
    ink = (0.08, 0.19, 0.32, 1)

    def __init__(self, avatar):
        ShtikerPage.__init__(self)
        self.avatar = avatar
        self.timeout = avatar.uniqueName('doodle-page-request')
        self.requestId = 0
        self.pending = None
        self.showcase = None
        self.active = False

    def load(self):
        self.label(self, TTLocalizer.DoodlePageTitle, (-.48, .559), .071)
        scenery = DirectFrame(parent=self, relief=DGG.FLAT, frameColor=(.31, .55, .62, 1),
                              frameSize=(-.878, -.082, -.259, .437))
        addMeadow(scenery)
        self.nameLabel = DirectLabel(parent=self, pos=(-.48, 0, .470), relief=None,
                                     text='', text_scale=.049, text_fg=self.ink, text_wordwrap=23)
        self.nameLabel.hide()
        self.preview = self.attachNewNode('doodle-preview')
        self.selectionLabel = self.label(self, '', (-.48, -.313), .052)
        self.ownershipLabel = self.label(self, '', (-.48, -.360), .038)
        self.equippedLabel = self.label(self, '', (-.48, -.450), .043)
        clothes = loader.loadModel('phase_3/models/gui/tt_m_gui_mat_mainGui')
        arrows = tuple(clothes.find('**/tt_t_gui_mat_shuffleArrow' + state)
                       for state in ('Up', 'Down', 'Up', 'Disabled'))
        self.previous = self.costumeArrow(arrows, -.708, -1, halfButtonScale, halfButtonHoverScale)
        self.following = self.costumeArrow(arrows, -.252, 1, halfButtonInvertScale, halfButtonInvertHoverScale)
        clothes.removeNode()
        self.apply = self.button(self, TTLocalizer.DoodlePageApply, (-.48, -.568), .31, self.applyLook)

        self.training = DirectFrame(parent=self, relief=None)
        self.label(self.training, TTLocalizer.DoodlePageTraining, (.46, .559), .067)
        self.label(self.training, TTLocalizer.DoodlePageTrainingHint, (.46, .463), .046)
        self.rows = {}
        for i, trick in enumerate(PetTricks.TrickId2scIds):
            z = .343 - i * .116
            row = DirectButton(
                parent=self.training, pos=(.46, 0, z), relief=DGG.FLAT,
                frameSize=(-.368, .375, -.055, .051), pressEffect=0,
                frameColor=((1, 1, 1, 0), (.68, .81, .60, 1), (.92, .96, .84, 1), (1, 1, 1, 0)),
                text=TTLocalizer.PetTrickStrings[trick], text_align=TextNode.ALeft,
                text_pos=(-.341, -.002), text_scale=.050, text_fg=(.05, .14, .4, 1),
                command=self.previewTrick, extraArgs=[trick],
            )
            bar = DirectWaitBar(parent=row, pos=(-.01, 0, .005), relief=DGG.SUNKEN,
                                frameSize=(0, .367, -.043, .043), borderWidth=(.008, .008),
                                frameColor=(.4, .6, .4, 1), barColor=(.9, 1, .7, 1),
                                range=1.01, text='', text_scale=.043, text_fg=(.05, .14, .4, 1),
                                text_align=TextNode.ALeft, text_pos=(.028, -.014))
            self.rows[trick] = (
                self.label(row, '', (-.341, -.039), .032, TextNode.ALeft),
                bar,
            )
        self.label(self.training, TTLocalizer.DoodlePageTrainingNote, (.46, -.499), .041)
        self.message = self.label(self, '', (0.46, 0.10), 0.049)
        self.retry = self.button(self, TTLocalizer.DoodlePageRetry, (0.46, -0.15), 0.31, self.refresh)

    def label(self, parent, text, pos, size, align=TextNode.ACenter):
        return DirectLabel(parent=parent, pos=(pos[0], 0, pos[1]), relief=None,
                           text=text, text_scale=size, text_align=align, text_fg=self.ink)

    def button(self, parent, text, pos, width, command, extraArgs=()):
        guiButton = loader.loadModel('phase_3/models/gui/quit_button')
        images = (guiButton.find('**/QuitBtn_UP'), guiButton.find('**/QuitBtn_DN'),
                  guiButton.find('**/QuitBtn_RLVR'), guiButton.find('**/QuitBtn_UP'))
        scale = (width / 0.37, 1, 1)
        btn = DirectButton(parent=parent, pos=(pos[0], 0, pos[1]), relief=None,
                           image=images, image_scale=scale, image3_color=(0.5, 0.5, 0.5, 0.5),
                           text=text, text_scale=0.055, text_pos=(0, -0.017),
                           text_fg=self.ink, text3_fg=(0.5, 0.5, 0.5, 0.75),
                           command=command, extraArgs=list(extraArgs))
        guiButton.removeNode()
        return btn

    def costumeArrow(self, images, x, direction, scale, hoverScale):
        return DirectButton(parent=self, relief=None, image=images, image_scale=scale,
                            image1_scale=hoverScale, image2_scale=hoverScale, pos=(x, 0, -.340),
                            frameSize=(-.078, .078, -.069, .069), command=self.cycle, extraArgs=[direction])

    def enter(self):
        ShtikerPage.enter(self)
        self.active = True
        self.accept('ownedDoodleChanged', self.refresh)
        self.accept('doodleEntitlementsChanged', self.updateSelector)
        self.accept('petTrickPhrasesChanged', self.updateTraining)
        self.refresh()

    def exit(self):
        self.active = False
        self.ignoreAll()
        taskMgr.remove(self.timeout)
        self.pending = None
        self.clearPet()
        # Book teardown destroys its child NodePaths before page.unload().
        if not self.isEmpty():
            ShtikerPage.exit(self)

    def unload(self):
        self.exit()
        ShtikerPage.unload(self)

    def clearPet(self):
        if self.showcase is not None:
            self.showcase.delete()
            self.showcase = None
        self.aptitudes = ()
        self.equipped = 0
        self.selected = 0

    def refresh(self):
        self.clearPet()
        self.nameLabel.hide()
        self.training.hide()
        self.retry.hide()
        self.message['text'] = TTLocalizer.DoodlePageLoading
        self.message.show()
        self.request(DoodlePageData.VIEW)

    def request(self, action):
        self.requestId = (self.requestId + 1) & 0xffffffff
        petId = getattr(self.avatar, 'petId', 0)
        self.pending = (self.requestId, petId)
        taskMgr.remove(self.timeout)
        taskMgr.doMethodLater(10, self.requestTimedOut, self.timeout)
        self.updateSelector()
        self.avatar.sendUpdate('requestDoodlePage', [self.requestId, petId, action])

    def requestTimedOut(self, task):
        self.pending = None
        self.showUnavailable()
        return task.done

    def showUnavailable(self):
        self.clearPet()
        self.nameLabel.hide()
        self.training.hide()
        self.retry.show()
        self.message['text'] = TTLocalizer.DoodlePageUnavailable
        self.message.show()
        self.updateSelector()

    def receiveData(self, requestId, status, petId, name, dna, aptitudes, equipped):
        if (not self.active or self.pending != (requestId, petId)
                or petId != getattr(self.avatar, 'petId', 0)):
            return
        taskMgr.remove(self.timeout)
        self.pending = None
        if status == DoodlePageData.Status.NO_PET:
            self.message['text'] = TTLocalizer.DoodlePageNoPet
            self.message.show()
            self.updateSelector()
            return
        if status == DoodlePageData.Status.UNAVAILABLE or len(dna) != len(DoodlePageData.DNA_FIELDS):
            self.showUnavailable()
            return
        if self.showcase is None:
            self.selected = equipped
            self.showcase = DoodleShowcase(self.preview, dna, equipped)
        self.nameLabel['text'] = name
        self.nameLabel.show()
        self.equipped = equipped
        self.aptitudes = aptitudes
        self.updateTraining()
        self.message.hide()
        self.training.show()
        self.updateSelector()
        if status == DoodlePageData.Status.LOCKED:
            self.ownershipLabel['text'] = TTLocalizer.DoodlePagePreviewLocked

    def owns(self, look):
        return look == 0 or bool(self.avatar.holidayDoodleEntitlements & look)

    def cycle(self, offset):
        self.selected = self.looks[(self.looks.index(self.selected) + offset) % len(self.looks)]
        self.updateSelector()

    def applyLook(self):
        if self.showcase is not None and self.pending is None and self.selected != self.equipped and self.owns(self.selected):
            self.showcase.stop()
            self.showcase.startAmbient()
            self.request(self.selected)

    def previewTrick(self, trick):
        if self.active and self.showcase is not None:
            self.showcase.playTrick(trick)

    def updateSelector(self):
        names = TTLocalizer.DoodlePageLooks
        if self.showcase is None:
            owned = ', '.join(names[look] for look in self.looks if self.owns(look))
            self.selectionLabel['text'] = TTLocalizer.DoodlePageCostumes
            self.ownershipLabel['text'] = ''
            self.equippedLabel['text'] = owned
            self.previous.hide()
            self.following.hide()
            self.apply.hide()
            return
        owned = self.owns(self.selected)
        self.selectionLabel['text'] = names[self.selected]
        self.ownershipLabel['text'] = TTLocalizer.DoodlePageOwned if owned else TTLocalizer.DoodlePagePreviewLocked
        self.equippedLabel['text'] = (TTLocalizer.DoodlePageSaving if self.pending else
                                      TTLocalizer.DoodlePageEquipped % names[self.equipped])
        self.previous.show()
        self.following.show()
        self.previous['state'] = self.following['state'] = DGG.DISABLED if self.pending else DGG.NORMAL
        self.apply.show()
        self.apply['state'] = DGG.NORMAL if owned and self.pending is None and self.selected != self.equipped else DGG.DISABLED
        self.showcase.setLook(self.selected)

    def updateTraining(self):
        if self.showcase is None:
            return
        learned = getattr(self.avatar, 'petTrickPhrases', ())
        for trick, (availability, bar) in self.rows.items():
            # Stock pets treat missing entries in a legacy aptitude array as zero.
            aptitude = self.aptitudes[trick] if trick < len(self.aptitudes) else 0.0
            current, _, nextPercent, maxed = DoodlePageData.trainingStats(trick, aptitude)
            availability['text'] = '' if trick in learned else TTLocalizer.DoodlePageUnavailableTrick
            text = f'{current} {TTLocalizer.Laff}'
            bar['text'] = f'{text}  {TTLocalizer.DoodlePageMaxed}' if maxed else text
            bar['value'] = nextPercent / 100 + .01
            bar['barColor'] = (.7, .8, .5, 1) if maxed else (.9, 1, .7, 1)
