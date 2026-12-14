from .PurchaseBase import *
from .GagPresetPanel import GagPresetControls
from toontown.toonbase import TTLocalizer
from toontown.toonbase import ToontownTimer
COUNT_UP_RATE = 0.15
DELAY_BEFORE_COUNT_UP = 1.25
DELAY_AFTER_COUNT_UP = 1.75
COUNT_DOWN_RATE = 0.075
DELAY_AFTER_COUNT_DOWN = 0.0
DELAY_AFTER_CELEBRATE = 3.0

class ClerkPurchase(PurchaseBase):
    activateMode = 'storePurchase'

    def __init__(self, toon, remain, doneEvent, requestRestock, abandonShop):
        PurchaseBase.__init__(self, toon, doneEvent)
        self.remain = remain
        self.requestRestock = requestRestock
        self.abandonShop = abandonShop
        self.presets = None

    def load(self):
        purchaseModels = loader.loadModel('phase_4/models/gui/gag_shop_purchase_gui')
        PurchaseBase.load(self, purchaseModels)
        self.backToPlayground = DirectButton(parent=self.frame, relief=None, scale=1.04, pos=(0.88, 0, -0.159), image=(purchaseModels.find('**/PurchScrn_BTN_UP'), purchaseModels.find('**/PurchScrn_BTN_DN'), purchaseModels.find('**/PurchScrn_BTN_RLVR')), text=TTLocalizer.GagShopDoneShopping, text_fg=(0, 0.1, 0.7, 1), text_scale=0.05, text_pos=(0, 0.015, 0), command=self.__handleBackToPlayground)
        self.pointDisplay.setPos(-1.61, 0, 0.215)
        self.pointDisplay.setScale(0.83)
        self.timer = ToontownTimer.ToontownTimer()
        self.timer.reparentTo(self.frame)
        self.timer.posInTopRightCorner()
        purchaseModels.removeNode()
        return

    def unload(self):
        PurchaseBase.unload(self)
        del self.backToPlayground
        del self.timer

    def isRestockPending(self):
        return self.presets is not None and self.presets.pendingId is not None

    def presetRestockResult(self, requestId, status, inventory, money):
        if self.presets is not None:
            self.presets.receiveResult(requestId, status, inventory, money)

    def handlePurchase(self, track, level):
        if self.presets is None or not (self.presets.modal or self.isRestockPending()):
            PurchaseBase.handlePurchase(self, track, level)

    def __handleBackToPlayground(self):
        if self.isRestockPending():
            self.abandonShop()
            return
        self.toon.inventory.reparentTo(hidden)
        self.toon.inventory.hide()
        self.handleDone(0)

    def __timerExpired(self):
        if self.isRestockPending():
            self.abandonShop()
        else:
            self.handleDone(0)

    def enterPurchase(self):
        PurchaseBase.enterPurchase(self)
        frame = self.toon.inventory.storePurchaseFrame
        self.backToPlayground.reparentTo(frame)
        self.pointDisplay.reparentTo(frame)
        self.statusLabel.reparentTo(frame)
        self.presets = GagPresetControls(frame, self.toon, self.requestRestock, self.backToPlayground['image'])
        self.timer.countdown(self.remain, self.__timerExpired)

    def exitPurchase(self):
        self.presets.destroy()
        self.presets = None
        self.timer.stop()
        PurchaseBase.exitPurchase(self)
        self.backToPlayground.reparentTo(self.frame)
        self.pointDisplay.reparentTo(self.frame)
        self.statusLabel.reparentTo(self.frame)
