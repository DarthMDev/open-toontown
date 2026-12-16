"""Compact preset controls alongside the live gag shop inventory."""

from direct.gui.DirectGui import DirectButton, DirectEntry, DirectFrame, DirectLabel, DGG
from panda3d.core import CardMaker, Point2

from toontown.toon import GagPresets
from toontown.toonbase import TTLocalizer as Text
from toontown.toonbase import ToontownGlobals
from toontown.toontowngui import TTDialog


class GagPresetControls:
    ink = (0.045, 0.11, 0.36, 1)

    def __init__(self, parent, toon, requestRestock, shopButtons):
        self.toon = toon
        self.requestRestock = requestRestock
        self.slots = GagPresets.loadSlots(base.settings, toon.doId)
        self.selected = self.firstPreset()
        self.popup = None
        self.modal = None
        self.dialog = None
        self.pendingId = None
        self.syncTask = toon.uniqueName('gag-preset-sync')

        self.body = DirectFrame(parent=parent, relief=None, sortOrder=2)
        self.shopButtons = shopButtons
        self.buttonModel = loader.loadModel('phase_3/models/gui/quit_button')
        self.yellowButtons = tuple(self.buttonModel.find('**/' + name)
                                   for name in ('QuitBtn_UP', 'QuitBtn_DN', 'QuitBtn_RLVR'))
        shop = loader.loadModel('phase_4/models/gui/gag_shop_purchase_gui')
        plate = shop.find('**/yellowPanel')
        minimum, maximum = self.shopButtons[0].getTightBounds()
        card = CardMaker('gagPresetCyanButton')
        card.setFrame(minimum.x, maximum.x, minimum.z, maximum.z)
        # Sample only the beveled Total Gags inset from the stock 256px atlas.
        # The larger yellow plate stays behind the widgets as before.
        card.setUvRange(Point2(10 / 256, 1 - 63 / 256), Point2(103 / 256, 1 - 15 / 256))
        cyan = self.buttonModel.attachNewNode(card.generate())
        cyan.setState(plate.node().getGeomState(0))
        self.selectedImages = (cyan,) * 4
        shop.removeNode()
        DirectLabel(parent=self.body, relief=None, pos=(-1.095, 0, 0.494),
                    text=Text.GagPresetsHeading, text_scale=0.057, text_fg=self.ink)
        calendar = loader.loadModel('phase_4/models/parties/tt_m_gui_sbk_calendar_box')
        arrows = tuple(calendar.find('**/downScroll_' + state) for state in ('up', 'down', 'hover', 'up'))
        self.dropdown = self.makeButton(
            '', -1.095, 0.343, self.openDropdown, frameSize=(-0.263, 0.263, -0.082, 0.082),
            image_scale=(1.2624, 1, 0.9), text_pos=(-0.050, -0.013), textMayChange=1,
            geom=arrows, geom_pos=(0.177, -0.01, 0), geom_scale=(0.82, 1, 1.25),
            geom3_color=(0.65, 0.65, 0.65, 1))
        calendar.removeNode()
        self.actions = DirectFrame(parent=self.body, relief=None)
        self.saveButton = self.makeButton(Text.GagPresetsSave, -1.095, 0.159, self.saveCurrent, parent=self.actions)
        self.renameButton = self.makeButton(Text.GagPresetsRename, -1.24, 0.015, self.rename,
                                            parent=self.actions, halfWidth=0.13)
        self.deleteButton = self.makeButton(Text.GagPresetsDelete, -0.95, 0.015, self.delete,
                                            parent=self.actions, halfWidth=0.13)
        self.applyButton = self.makeButton(Text.GagPresetsApply, -1.095, -0.133, self.reviewCheckout,
                                           parent=self.actions, yellow=True)
        self.status = DirectLabel(parent=self.body, relief=None, pos=(0.14, 0, -0.26),
                                  text='', text_scale=0.043, text_wordwrap=24,
                                  text_fg=self.ink, textMayChange=1)

        # Keep the live bag visible. Only suppress clicks on the grid/trash
        # while the clerk is reconciling an already confirmed Apply request.
        self.pendingShield = DirectFrame(parent=parent, sortOrder=32, relief=None, state=DGG.NORMAL,
                                         frameSize=(-0.77, 0.64, -0.40, 0.61), suppressMouse=1)
        self.refresh()

    def makeButton(self, label, x, z, command, *, parent=None, yellow=False, halfWidth=0.263, **overrides):
        options = dict(pos=(x, 0, z), frameSize=(-halfWidth, halfWidth, -0.061, 0.061),
                       image=self.yellowButtons if yellow else self.shopButtons,
                       image_scale=(halfWidth * 4.8, 1, 1.27 if yellow else 0.69),
                       image3_color=(0.65, 0.65, 0.65, 1), text=label,
                       text_scale=0.045 if halfWidth < 0.2 else 0.049,
                       text_pos=(0, -0.013), text_fg=self.ink,
                       text3_fg=(0.25, 0.25, 0.25, 1), command=command)
        options.update(overrides)
        return DirectButton(parent=self.body if parent is None else parent, relief=None, **options)

    @staticmethod
    def fitLabel(widget, label, width):
        text = widget.component('text0')
        limit = width / text.getTextScale()[0]
        if text.textNode.calcWidth(label) <= limit:
            return label
        while label and text.textNode.calcWidth(label + '...') > limit:
            label = label[:-1]
        return label + '...'

    def firstPreset(self):
        return next((index for index, entry in enumerate(self.slots) if entry is not None), 0)

    def refresh(self, message=''):
        pending = self.pendingId is not None
        record = self.slots[self.selected]
        name = record['name'] if record else Text.GagPresetsNew
        images = self.selectedImages if record else self.shopButtons
        if self.dropdown['image'] != images:
            self.dropdown['image'] = images
        # Leave a gap between a long preset label and the inset arrow.
        self.dropdown['text'] = self.fitLabel(self.dropdown, name, 0.35)
        self.dropdown['state'] = self.saveButton['state'] = DGG.DISABLED if pending else DGG.NORMAL
        for button in (self.renameButton, self.deleteButton, self.applyButton):
            button['state'] = DGG.NORMAL if record and not pending else DGG.DISABLED
        self.status['text'] = message
        if pending:
            self.pendingShield.show()
        else:
            self.pendingShield.hide()

    def openDropdown(self):
        if self.popup is not None or self.modal is not None or self.pendingId is not None:
            return
        options = [(index, record['name']) for index, record in enumerate(self.slots) if record]
        if None in self.slots:
            # A draft selection does not occupy storage until Save succeeds.
            free = self.selected if self.slots[self.selected] is None else self.slots.index(None)
            options.append((free, Text.GagPresetsAdd))
        self.popup = DirectButton(parent=aspect2d, sortOrder=40, relief=None, frameSize=(-4, 4, -1, 1),
                                  pressEffect=0, suppressMouse=1, suppressKeys=1, command=self.closeDropdown)
        self.actions.hide()
        anchor = self.dropdown.getPos(aspect2d)
        for position, (index, name) in enumerate(options):
            selected = index == self.selected and self.slots[index] is not None
            row = self.makeButton(
                '', anchor.x, anchor.z - 0.145 - 0.111 * position, self.select,
                parent=self.popup, sortOrder=1, frameSize=(-0.263, 0.263, -0.054, 0.054),
                image=self.selectedImages if selected else self.shopButtons,
                image_scale=(1.2624, 1, 0.61), textMayChange=1, extraArgs=[index])
            row['text'] = self.fitLabel(row, name, 0.46)

    def closeDropdown(self):
        if self.popup is not None:
            self.popup.destroy()
            self.popup = None
            self.actions.show()

    def select(self, index):
        self.closeDropdown()
        self.selected = index
        self.refresh()

    def store(self, value, message):
        slots = list(self.slots)
        slots[self.selected] = value
        if GagPresets.saveSlots(base.settings, self.toon.doId, slots):
            self.slots = slots
            if value is None:
                self.selected = self.firstPreset()
        else:
            message = Text.GagPresetsStorageError
        self.refresh(message)

    def snapshot(self, name):
        return {'name': name, 'counts': GagPresets.presetCounts(self.toon.inventory.makeNetString())}

    def saveCurrent(self):
        record = self.slots[self.selected]
        if record is None:
            self.promptName(Text.GagPresetsDefaultName % (self.selected + 1),
                            Text.GagPresetsNameTitle, Text.GagPresetsNameInstruction)
        else:
            name = record['name']
            self.confirm(Text.GagPresetsReplaceConfirm % name,
                         lambda: self.store(self.snapshot(name), Text.GagPresetsSaved))

    def openModal(self):
        self.closeDropdown()
        self.modal = DirectFrame(parent=aspect2d, sortOrder=50, state=DGG.NORMAL,
                                 frameSize=(-4, 4, -1, 1), frameColor=(0, 0, 0, 0.55),
                                 suppressMouse=1, suppressKeys=1)

    def closeModal(self):
        self.modal.destroy()
        self.modal = None
        self.dialog = None

    def confirm(self, question, onYes):
        self.openModal()
        self.dialog = TTDialog.TTDialog(parent=self.modal, style=TTDialog.YesNo, text=question,
                                       text_scale=0.061, text_wordwrap=30, text_fg=self.ink,
                                       image_color=(1, 0.88, 0.55, 1), fadeScreen=0,
                                       buttonSize=(-0.085, 0.085, -0.15, 0.075),
                                       button_scale=1.15, buttonPadSF=1.65,
                                       command=self.finishConfirm, extraArgs=[onYes])

    def finishConfirm(self, value, onYes):
        if self.dialog is None:
            return
        self.closeModal()
        if value == DGG.DIALOG_OK:
            onYes()

    def delete(self):
        name = self.slots[self.selected]['name']
        self.confirm(Text.GagPresetsDeleteConfirm % name, lambda: self.store(None, Text.GagPresetsDeleted))

    def rename(self):
        self.promptName(self.slots[self.selected]['name'],
                        Text.GagPresetsRenameTitle, Text.GagPresetsRenameInstruction)

    def promptName(self, name, title, instruction):
        self.openModal()
        # Match AvatarChoice's Delete Toon card using its visual assets only.
        frame = DirectFrame(parent=self.modal, relief=None, image=DGG.getDefaultDialogGeom(),
                            image_color=ToontownGlobals.GlobalDialogColor, image_scale=(1.4, 1, 1),
                            text=instruction, text_scale=0.06, text_pos=(0, 0.23), text_wordwrap=19)
        DirectLabel(parent=frame, relief=None, pos=(0, 0, 0.35), text=title, text_scale=0.08)
        self.nameStatus = DirectLabel(parent=frame, relief=None, pos=(0, 0, 0.015), text='',
                                      text_scale=0.049, text_wordwrap=26, textMayChange=1)
        balloon = loader.loadModel('phase_3/models/props/chatbox_input')
        # The stock short confirmation field is widened for preset names.
        self.nameEntry = DirectEntry(parent=frame, relief=None, image=balloon, image_scale=(1.84, 1, 1),
                                     image1_color=(0.8, 0.8, 0.8, 1), pos=(-0.53, 0, -0.16),
                                     scale=0.064, width=17, numLines=1, focus=1, cursorKeys=1,
                                     frameSize=(-0.95, 17.5, -0.70, 1.70),
                                     overflow=1, initialText=name, command=self.submitName)
        self.nameEntry.resetFrameSize()
        balloon.removeNode()
        buttons = loader.loadModel('phase_3/models/gui/dialog_box_buttons_gui')
        ok = tuple(buttons.find('**/ChtBx_OKBtn_' + state) for state in ('UP', 'DN', 'Rllvr'))
        cancel = tuple(buttons.find('**/CloseBtn_' + state) for state in ('UP', 'DN', 'Rllvr'))
        for x, images, label, command in (
                (-0.22, ok, Text.AvatarChoiceDeletePasswordOK, self.acceptName),
                (0.20, cancel, Text.AvatarChoiceDeletePasswordCancel, self.closeModal)):
            DirectButton(parent=frame, relief=None, image=images, pos=(x, 0, -0.35),
                         text=label, text_scale=0.05, text_pos=(0, -0.10),
                         frameSize=(-0.135, 0.135, -0.127, 0.084), command=command)
        buttons.removeNode()

    def acceptName(self):
        self.submitName(self.nameEntry.get())

    def submitName(self, value):
        name = value.strip()
        if not name or not name.isprintable() or len(name) > GagPresets.NAME_LIMIT:
            self.nameStatus['text'] = Text.GagPresetsInvalidName % GagPresets.NAME_LIMIT
            return
        record = self.slots[self.selected]
        self.closeModal()
        self.store(dict(record, name=name) if record else self.snapshot(name), Text.GagPresetsSaved)

    def reviewCheckout(self):
        if self.pendingId is not None or self.modal is not None:
            return
        record = self.slots[self.selected]
        if not record:
            return
        target = bytes(record['counts'])
        quote = GagPresets.quote(self.toon, target, GagPresets.EQUIP)
        if quote.status != GagPresets.OK:
            self.refresh(self.resultText(quote.status))
            return
        inventory = self.toon.inventory
        bagCount = inventory.countPropsInList(inventory.makeFromNetString(quote.inventory))
        message = Text.GagPresetsApplyConfirm % (
            record['name'], sum(quote.removals), sum(quote.additions), quote.cost, bagCount)
        self.confirm(message, lambda: self.submitCheckout(target, quote))

    def submitCheckout(self, target, quote):
        if self.pendingId is None:
            inventory = self.toon.inventory
            if inventory.activateMode == 'storePurchaseDelete':
                inventory.setActivateMode('storePurchase' if self.toon.getMoney() else 'storePurchaseBroke')
            self.pendingId = self.requestRestock(GagPresets.EQUIP, target, quote)
            self.pendingCost = quote.cost
            self.refresh(Text.GagPresetsWaiting)

    def receiveResult(self, requestId, status, inventory, money):
        if requestId != self.pendingId:
            return
        if status == GagPresets.CLOSED:
            self.refresh(Text.GagPresetsShopClosed)
            return
        taskMgr.remove(self.syncTask)

        # The owner reply and normal Toon fields can arrive in either order.
        def waitForFields(task):
            if self.toon.inventory.makeNetString() != inventory or self.toon.getMoney() != money:
                return task.again
            self.pendingId = None
            message = Text.GagPresetsApplied % self.pendingCost if status == GagPresets.OK else self.resultText(status)
            self.refresh(message)
            return task.done

        taskMgr.doMethodLater(0.05, waitForFields, self.syncTask)

    @staticmethod
    def resultText(status):
        return {
            GagPresets.CHANGED: Text.GagPresetsChanged,
            GagPresets.UNAVAILABLE: Text.GagPresetsEquipUnavailable,
            GagPresets.ITEM_LIMIT: Text.GagPresetsItemLimit,
            GagPresets.BAG_FULL: Text.GagPresetsBagFull,
            GagPresets.NO_BEANS: Text.GagPresetsNoBeans,
            GagPresets.SATISFIED: Text.GagPresetsEquipSatisfied,
        }.get(status, Text.GagPresetsInvalid)

    def destroy(self):
        taskMgr.remove(self.syncTask)
        self.closeDropdown()
        if self.modal is not None:
            self.closeModal()
        self.pendingShield.destroy()
        self.body.destroy()
        self.buttonModel.removeNode()
