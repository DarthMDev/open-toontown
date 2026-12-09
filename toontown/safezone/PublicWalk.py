from panda3d.core import *
from toontown.toonbase.ToontownGlobals import *
from direct.directnotify import DirectNotifyGlobal
from otp.otpbase import OTPGlobals
from . import Walk

class PublicWalk(Walk.Walk):
    notify = DirectNotifyGlobal.directNotify.newCategory('PublicWalk')

    def __init__(self, parentFSM, doneEvent):
        Walk.Walk.__init__(self, doneEvent)
        self.parentFSM = parentFSM
        self.previousFOV = None
        self.isSprinting = False
        self.slowWalk = 0

    def load(self):
        Walk.Walk.load(self)

    def unload(self):
        Walk.Walk.unload(self)
        del self.parentFSM

    def enter(self, slowWalk = 0):
        Walk.Walk.enter(self, slowWalk)
        self.slowWalk = slowWalk
        self.isSprinting = False
        base.localAvatar.book.showButton()
        self.accept(StickerBookHotkey, self.__handleStickerBookEntry)
        self.accept('enterStickerBook', self.__handleStickerBookEntry)
        self.accept(OptionsPageHotkey, self.__handleOptionsEntry)
        self.accept(SprintHotkey, self.startSprint)
        self.accept(SprintHotkeyOff, self.stopSprint)
        self.accept('toggleSprint', self.toggleSprint)
        base.localAvatar.laffMeter.start()
        base.localAvatar.beginAllowPies()

    def exit(self):
        self.stopSprint()
        Walk.Walk.exit(self)
        base.localAvatar.book.hideButton()
        self.ignore(StickerBookHotkey)
        self.ignore('enterStickerBook')
        self.ignore(OptionsPageHotkey)
        self.ignore(SprintHotkey)
        self.ignore(SprintHotkeyOff)
        self.ignore('toggleSprint')
        base.localAvatar.laffMeter.stop()
        base.localAvatar.endAllowPies()

    def toggleSprint(self):
        if self.isSprinting:
            self.stopSprint()
        else:
            self.startSprint()

    def startSprint(self):
        if not hasattr(base, 'localAvatar') or not base.localAvatar:
            return
        if base.localAvatar.getHp() <= 0 or self.isSprinting or self.slowWalk:
            return                         # no sprinting while sad, or where the walk is meant to be slow
        self.previousFOV = base.localAvatar.fov
        base.localAvatar.controlManager.setSpeeds(
            OTPGlobals.ToonForwardSprintSpeed,
            OTPGlobals.ToonJumpForce,
            OTPGlobals.ToonReverseSprintSpeed,
            OTPGlobals.ToonRotateSpeed,
        )
        self.isSprinting = True
        base.localAvatar.lerpCameraFov(self.previousFOV + 20, 0.5)

    def stopSprint(self):
        if not hasattr(base, 'localAvatar') or not base.localAvatar:
            self.isSprinting = False
            return
        if not self.isSprinting:
            return
        self.isSprinting = False
        if base.localAvatar.getHp() > 0:
            base.localAvatar.setWalkSpeedNormal()
        if self.previousFOV is not None:
            base.localAvatar.lerpCameraFov(self.previousFOV, 1.0)

    def __handleStickerBookEntry(self):
        currentState = base.localAvatar.animFSM.getCurrentState().getName()
        if currentState == 'jumpAirborne':
            return
        if base.localAvatar.book.isObscured():
            return
        else:
            doneStatus = {}
            doneStatus['mode'] = 'StickerBook'
            messenger.send(self.doneEvent, [doneStatus])
            return

    def __handleOptionsEntry(self):
        currentState = base.localAvatar.animFSM.getCurrentState().getName()
        if currentState == 'jumpAirborne':
            return
        if base.localAvatar.book.isObscured():
            return
        else:
            doneStatus = {}
            doneStatus['mode'] = 'Options'
            messenger.send(self.doneEvent, [doneStatus])
            return
