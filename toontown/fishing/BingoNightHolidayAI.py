from direct.directnotify import DirectNotifyGlobal
from toontown.ai import HolidayBaseAI


class BingoNightHolidayAI(HolidayBaseAI.HolidayBaseAI):
    """Bingo Night as a holiday (Wednesdays in the original game): while it is on, every pond plays fish bingo and Rare+ fish drop rates
    are doubled. The game itself is FishBingoScheduleAI and DistributedPondBingoManagerAI; this only switches it on and off. Runs automatically
    on Wednesdays, and can be overridden in gameconfig.json with "fish_bingo": "on" or "off"."""
    notify = DirectNotifyGlobal.directNotify.newCategory('BingoNightHolidayAI')

    def start(self):
        schedule = getattr(self.air, 'fishBingoSchedule', None)
        if schedule is not None:
            count = getattr(schedule, 'holidayCount', 0) + 1
            schedule.holidayCount = count
            schedule.holidayOn = True

    def stop(self):
        schedule = getattr(self.air, 'fishBingoSchedule', None)
        if schedule is not None:
            count = max(0, getattr(schedule, 'holidayCount', 0) - 1)
            schedule.holidayCount = count
            schedule.holidayOn = count > 0
