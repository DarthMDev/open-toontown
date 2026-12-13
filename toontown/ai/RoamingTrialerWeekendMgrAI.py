from direct.directnotify import DirectNotifyGlobal
from toontown.ai import HolidayBaseAI


class RoamingTrialerWeekendMgrAI(HolidayBaseAI.HolidayBaseAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('RoamingTrialerWeekendMgrAI')
    PostName = 'RoamingTrialerWeekend'
    StartStopMsg = 'RoamingTrialerWeekendStartStop'

    def __init__(self, air, holidayId):
        HolidayBaseAI.HolidayBaseAI.__init__(self, air, holidayId)

    def start(self):
        bboard.post(self.PostName, True)
        news = getattr(self.air, 'newsManager', None)
        if news is not None:
            news.roamingTrialerWeekendStart()
        messenger.send(self.StartStopMsg)

    def stop(self):
        if bboard.has(self.PostName):
            bboard.remove(self.PostName)
        news = getattr(self.air, 'newsManager', None)
        if news is not None:
            news.roamingTrialerWeekendEnd()
        messenger.send(self.StartStopMsg)
