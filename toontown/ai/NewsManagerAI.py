from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectAI import DistributedObjectAI


class NewsManagerAI(DistributedObjectAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('NewsManagerAI')

    def __init__(self, air):
        DistributedObjectAI.__init__(self, air)
        self.weeklyCalendarHolidays = []
        self.yearlyCalendarHolidays = []
        self.oncelyCalendarHolidays = []
        self.relativelyCalendarHolidays = []
        self.multipleStartHolidays = []

    def generate(self):
        DistributedObjectAI.generate(self)
        self.accept('avatarEntered', self.__handleAvatarEntered)

    def delete(self):
        self.ignoreAll()
        DistributedObjectAI.delete(self)

    def __handleAvatarEntered(self, avatar):
        if avatar is not None:
            self.sendUpdateToAvatarId(avatar.getDoId(), 'holidayNotify', [])

    def sendSystemMessage(self, message, style=0):
        self.sendUpdate('sendSystemMessage', [message, style])

    def d_setHolidayIdList(self, holidayIds):
        """Tell every player in this district which holidays are on. The list is kept by the server, so players who arrive later get it too."""
        self.sendUpdate('setHolidayIdList', [list(holidayIds)])

    def bingoWin(self, zoneId=0):
        self.sendUpdate('setBingoWin', [int(zoneId)])

    def bingoStart(self):
        self.sendUpdate('setBingoStart', [])

    def bingoEnd(self):
        self.sendUpdate('setBingoEnd', [])

    def circuitRaceStart(self):
        self.sendUpdate('setCircuitRaceStart', [])

    def circuitRaceEnd(self):
        self.sendUpdate('setCircuitRaceEnd', [])

    def trolleyHolidayStart(self):
        self.sendUpdate('setTrolleyHolidayStart', [])

    def trolleyHolidayEnd(self):
        self.sendUpdate('setTrolleyHolidayEnd', [])

    def trolleyWeekendStart(self):
        self.sendUpdate('setTrolleyWeekendStart', [])

    def trolleyWeekendEnd(self):
        self.sendUpdate('setTrolleyWeekendEnd', [])

    def roamingTrialerWeekendStart(self):
        self.sendUpdate('setRoamingTrialerWeekendStart', [])

    def roamingTrialerWeekendEnd(self):
        self.sendUpdate('setRoamingTrialerWeekendEnd', [])

    def clearCalendarHolidays(self):
        self.weeklyCalendarHolidays = []
        self.yearlyCalendarHolidays = []
        self.oncelyCalendarHolidays = []
        self.relativelyCalendarHolidays = []
        self.multipleStartHolidays = []

    def addWeeklyCalendarHoliday(self, holidayId, dayOfTheWeek):
        self.weeklyCalendarHolidays.append((holidayId, dayOfTheWeek))

    def getWeeklyCalendarHolidays(self):
        return self.weeklyCalendarHolidays

    def sendWeeklyCalendarHolidays(self):
        self.sendUpdate('setWeeklyCalendarHolidays', [self.weeklyCalendarHolidays])

    def addYearlyCalendarHoliday(self, holidayId, firstStartTime, lastEndTime):
        self.yearlyCalendarHolidays.append((holidayId, list(firstStartTime), list(lastEndTime)))

    def getYearlyCalendarHolidays(self):
        return self.yearlyCalendarHolidays

    def sendYearlyCalendarHolidays(self):
        self.sendUpdate('setYearlyCalendarHolidays', [self.yearlyCalendarHolidays])

    def addOncelyCalendarHoliday(self, holidayId, firstStartTime, lastEndTime):
        self.oncelyCalendarHolidays.append((holidayId, list(firstStartTime), list(lastEndTime)))

    def getOncelyCalendarHolidays(self):
        return self.oncelyCalendarHolidays

    def sendOncelyCalendarHolidays(self):
        self.sendUpdate('setOncelyCalendarHolidays', [self.oncelyCalendarHolidays])

    def addMultipleStartHoliday(self, holidayId, startAndEndList):
        normalized = [(list(start), list(end)) for start, end in startAndEndList]
        self.multipleStartHolidays.append((holidayId, normalized))

    def getMultipleStartHolidays(self):
        return self.multipleStartHolidays

    def sendMultipleStartHolidays(self):
        self.sendUpdate('setMultipleStartHolidays', [self.multipleStartHolidays])

    def addRelativelyCalendarHoliday(self, holidayId, firstStartTime, lastEndTime):
        self.relativelyCalendarHolidays.append((holidayId, list(firstStartTime), list(lastEndTime)))

    def getRelativelyCalendarHolidays(self):
        return self.relativelyCalendarHolidays

    def sendRelativelyCalendarHolidays(self):
        self.sendUpdate('setRelativelyCalendarHolidays', [self.relativelyCalendarHolidays])

    def sendAllCalendarHolidays(self):
        self.sendWeeklyCalendarHolidays()
        self.sendYearlyCalendarHolidays()
        self.sendOncelyCalendarHolidays()
        self.sendRelativelyCalendarHolidays()
        self.sendMultipleStartHolidays()
