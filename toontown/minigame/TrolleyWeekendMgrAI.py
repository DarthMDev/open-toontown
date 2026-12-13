from direct.directnotify import DirectNotifyGlobal
from toontown.ai import HolidayBaseAI


class TrolleyWeekendMgrAI(HolidayBaseAI.HolidayBaseAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('TrolleyWeekendMgrAI')
    PostName = 'TrolleyWeekend'
    StartStopMsg = 'TrolleyWeekendStartStop'

    def __init__(self, air, holidayId):
        HolidayBaseAI.HolidayBaseAI.__init__(self, air, holidayId)

    def start(self):
        bboard.post(TrolleyWeekendMgrAI.PostName, True)
        news = getattr(self.air, 'newsManager', None)
        if news is not None:
            news.trolleyWeekendStart()
        messenger.send(TrolleyWeekendMgrAI.StartStopMsg)

    def stop(self):
        if bboard.has(TrolleyWeekendMgrAI.PostName):
            bboard.remove(TrolleyWeekendMgrAI.PostName)
        news = getattr(self.air, 'newsManager', None)
        if news is not None:
            news.trolleyWeekendEnd()
        messenger.send(TrolleyWeekendMgrAI.StartStopMsg)
