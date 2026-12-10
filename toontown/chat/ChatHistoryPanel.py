from direct.gui.DirectGui import *
from panda3d.core import TextNode, Vec4
from otp.otpbase import OTPGlobals
from otp.chat.TalkGlobals import TALK_WHISPER

LINES = 9          # messages shown at once
KEEP = 300         # the panel only ever looks at this many of the newest messages


class ChatHistoryPanel:
    """A box under the chat buttons that lists the chat the toon has received this session, newest at the bottom.
    The data is the TalkAssistant's history (already kept by the client); Older/Newer page through it."""

    def __init__(self):
        self.page = 0                      # 0 = the newest LINES messages
        gui = loader.loadModel('phase_3/models/gui/quit_button')
        img = (gui.find('**/QuitBtn_UP'), gui.find('**/QuitBtn_DN'), gui.find('**/QuitBtn_RLVR'))
        self.frame = DirectFrame(parent=aspect2dp, relief=None, image=DGG.getDefaultDialogGeom(), image_scale=(1.75, 1, 1.05),
                                 image_color=OTPGlobals.GlobalDialogColor, pos=(0, 0, 0.05), scale=1.45, sortOrder=DGG.FOREGROUND_SORT_INDEX + 100)
        self.title = DirectLabel(parent=self.frame, relief=None, text='Chat history', text_scale=0.06, text_fg=(0, 0, 0, 1), pos=(0, 0, 0.44))
        self.text = OnscreenText(parent=self.frame, text='', pos=(-0.82, 0.37), scale=0.043, fg=(0, 0, 0, 1), align=TextNode.ALeft,
                                 wordwrap=36, mayChange=True)
        self.older = DirectButton(parent=self.frame, image=img, image_scale=(0.6, 1, 0.9), relief=None, text='Older', text_scale=0.04,
                                  text_pos=(0, -0.012), pos=(-0.55, 0, -0.47), command=self.__turn, extraArgs=[1])
        self.newer = DirectButton(parent=self.frame, image=img, image_scale=(0.6, 1, 0.9), relief=None, text='Newer', text_scale=0.04,
                                  text_pos=(0, -0.012), pos=(-0.2, 0, -0.47), command=self.__turn, extraArgs=[-1])
        self.close = DirectButton(parent=self.frame, image=img, image_scale=(0.6, 1, 0.9), relief=None, text='Close', text_scale=0.04,
                                  text_pos=(0, -0.012), pos=(0.65, 0, -0.47), command=self.hide)
        gui.removeNode()
        self.frame.hide()

    def isShown(self):
        return not self.frame.isHidden()

    def toggle(self):
        if self.isShown():
            self.hide()
        else:
            self.page = 0
            self.__fill()
            self.frame.show()

    def hide(self):
        self.frame.hide()

    def __turn(self, direction):
        self.page = max(0, self.page + direction)
        self.__fill()

    @staticmethod
    def __line(m):
        who = m.getSenderAvatarName() or '?'
        if m.getTalkType() == TALK_WHISPER:
            if m.getSenderAvatarId() == getattr(base.localAvatar, 'doId', None):
                return '[to %s] %s' % (m.getReceiverAvatarName() or '?', m.getBody())
            return '[whisper] %s: %s' % (who, m.getBody())
        return '%s: %s' % (who, m.getBody())

    def __fill(self):
        history = base.talkAssistant.getAllCompleteText()[-KEEP:]
        maxPage = max(0, (len(history) - 1) // LINES)
        self.page = min(self.page, maxPage)
        end = len(history) - self.page * LINES
        shown = history[max(0, end - LINES):end]
        lines = [self.__line(m).replace('\x07', '*') for m in shown]
        self.text.setText('\n'.join(lines) if lines else 'No chat yet.')
        self.older['state'] = DGG.NORMAL if self.page < maxPage else DGG.DISABLED
        self.newer['state'] = DGG.NORMAL if self.page > 0 else DGG.DISABLED

    def destroy(self):
        self.frame.destroy()
