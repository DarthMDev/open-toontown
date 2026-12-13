from direct.directnotify import DirectNotifyGlobal
from toontown.ai import HolidayBaseAI


class TrolleyHolidayMgrAI(HolidayBaseAI.HolidayBaseAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('TrolleyHolidayMgrAI')
    PostName = 'TrolleyHoliday'
    StartStopMsg = 'TrolleyHolidayStartStop'

    def __init__(self, air, holidayId):
        HolidayBaseAI.HolidayBaseAI.__init__(self, air, holidayId)

    def start(self):
        count = bboard.get(TrolleyHolidayMgrAI.PostName, 0) + 1
        bboard.post(TrolleyHolidayMgrAI.PostName, count)
        if count == 1:
            news = getattr(self.air, 'newsManager', None)
            if news is not None:
                news.trolleyHolidayStart()
            messenger.send(TrolleyHolidayMgrAI.StartStopMsg)

    def stop(self):
        count = bboard.get(TrolleyHolidayMgrAI.PostName, 0) - 1
        if count <= 0:
            if bboard.has(TrolleyHolidayMgrAI.PostName):
                bboard.remove(TrolleyHolidayMgrAI.PostName)
            news = getattr(self.air, 'newsManager', None)
            if news is not None:
                news.trolleyHolidayEnd()
            messenger.send(TrolleyHolidayMgrAI.StartStopMsg)
        else:
            bboard.post(TrolleyHolidayMgrAI.PostName, count)
