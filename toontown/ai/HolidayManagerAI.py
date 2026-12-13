import datetime
import traceback

from direct.directnotify import DirectNotifyGlobal
from toontown.toonbase import GameConfig
from toontown.toonbase import ToontownGlobals


class HolidayManagerAI:
    """Decides which holidays are on and tells the players. The district announces the list through its news manager; the client does the rest
    (street decorations, a spooky sky, the holiday's Speed Chat phrases). A holiday is on between two dates (the server's date), or the person
    running the server can force it on or off in gameconfig.json:  {"halloween": "auto"}  ("auto" = by date, "on", or "off"); the same for every
name in SCHEDULE. Holidays with a server side (Trick-or-Treat, caroling, fireworks, invasions, Bingo Night...) also get their runner
(see runnerFor) started and stopped with them."""
    notify = DirectNotifyGlobal.directNotify.newCategory('HolidayManagerAI')
    CHECK_EVERY = 60.0                # seconds between looks at the date and the settings

    # name -> (the holiday ids it turns on, first day, last day, weekdays or None); a day is (month, day), both ends included (a range may
    # wrap past New Year); weekdays is a set of datetime weekday numbers (Monday is 0) the holiday is on, or None for every day
    SCHEDULE = {
        'halloween': ([ToontownGlobals.HALLOWEEN_PROPS, ToontownGlobals.HALLOWEEN_COSTUMES], (10, 20), (11, 1), None),
        'trick_or_treat': ([ToontownGlobals.TRICK_OR_TREAT], (10, 20), (11, 1), None),
        'black_cat_day': ([ToontownGlobals.BLACK_CAT_DAY], (10, 31), (10, 31), None),
        'halloween_invasion': ([ToontownGlobals.HALLOWEEN], (10, 31), (11, 1), None),
        'winter': ([ToontownGlobals.WINTER_DECORATIONS, ToontownGlobals.WINTER_CAROLING], (12, 1), (1, 3), None),
        'new_years_fireworks': ([ToontownGlobals.NEWYEARS_FIREWORKS], (12, 31), (1, 1), None),
        'july4_fireworks': ([ToontownGlobals.JULY4_FIREWORKS], (6, 30), (7, 4), None),
        'valentines': ([ToontownGlobals.VALENTINES_DAY], (2, 7), (2, 15), None),
        'april_fools': ([ToontownGlobals.APRIL_FOOLS_COSTUMES], (3, 31), (4, 7), None),
        'fish_bingo': ([ToontownGlobals.FISH_BINGO_NIGHT], (1, 1), (12, 31), {2}),
        'polar_place': ([ToontownGlobals.POLAR_PLACE_EVENT], (1, 1), (12, 31), None),
        'resistance_event': ([ToontownGlobals.RESISTANCE_EVENT], (1, 1), (12, 31), None),
        'jellybean_days': ([ToontownGlobals.JELLYBEAN_TROLLEY_HOLIDAY, ToontownGlobals.JELLYBEAN_FISHING_HOLIDAY, ToontownGlobals.JELLYBEAN_PARTIES_HOLIDAY], (1, 1), (12, 31), {5, 6}),
        'circuit_racing': ([ToontownGlobals.CIRCUIT_RACING], (1, 1), (12, 31), {0}),
        'circuit_racing_event': ([ToontownGlobals.CIRCUIT_RACING_EVENT], (5, 21), (5, 24), None),
        'trolley_holiday': ([ToontownGlobals.TROLLEY_HOLIDAY], (1, 1), (12, 31), {3}),
        'jellybean_day': ([ToontownGlobals.JELLYBEAN_DAY], (4, 22), (4, 22), None),
        'march_invasion': ([ToontownGlobals.MARCH_INVASION], (3, 14), (3, 15), None),
        'trolley_weekend': ([ToontownGlobals.TROLLEY_WEEKEND], (1, 1), (12, 31), {5, 6}),
        'roaming_trialer_weekend': ([ToontownGlobals.ROAMING_TRIALER_WEEKEND], (1, 1), (12, 31), {5, 6}),
        'more_xp': ([ToontownGlobals.MORE_XP_HOLIDAY], (1, 1), (12, 31), None),
        'victory_party': ([ToontownGlobals.VICTORY_PARTY_HOLIDAY], (7, 21), (8, 17), None),
        'crashed_leaderboard': ([ToontownGlobals.CRASHED_LEADERBOARD], (4, 1), (5, 21), None),
        'election_promotion': ([ToontownGlobals.ELECTION_PROMOTION], (1, 1), (1, 22), None),
        'silly_test': ([ToontownGlobals.SILLY_TEST], (1, 1), (12, 31), None),
    }
    # holidays that change the economy, or were one-off promotions, are off unless gameconfig.json asks for them ("auto" or "on")
    DEFAULT_OFF = (
        'jellybean_days', 'polar_place', 'resistance_event', 'fish_bingo',
        'trolley_weekend', 'roaming_trialer_weekend', 'more_xp',
        'victory_party', 'crashed_leaderboard', 'election_promotion', 'silly_test',
    )

    CALENDAR_WEEKLY = {
        'fish_bingo': (ToontownGlobals.FISH_BINGO_NIGHT, 2),
        'circuit_racing': (ToontownGlobals.CIRCUIT_RACING, 0),
        'trolley_holiday': (ToontownGlobals.TROLLEY_HOLIDAY, 3),
        'silly_saturday': (ToontownGlobals.SILLY_SATURDAY_BINGO, 5),
    }

    CALENDAR_YEARLY = {
        'halloween': [(ToontownGlobals.HALLOWEEN_PROPS, [10, 20, 0, 0, 1], [11, 1, 23, 59, 59])],
        'trick_or_treat': [(ToontownGlobals.TRICK_OR_TREAT, [10, 20, 0, 0, 1], [11, 1, 23, 59, 59])],
        'black_cat_day': [(ToontownGlobals.BLACK_CAT_DAY, [10, 31, 0, 0, 1], [10, 31, 23, 59, 59])],
        'halloween_invasion': [(ToontownGlobals.HALLOWEEN, [10, 31, 0, 0, 1], [11, 1, 23, 59, 59])],
        'winter': [
            (ToontownGlobals.WINTER_DECORATIONS, [12, 1, 0, 0, 1], [1, 3, 23, 59, 59]),
            (ToontownGlobals.WINTER_CAROLING, [12, 1, 0, 0, 1], [1, 3, 23, 59, 59]),
        ],
        'new_years_fireworks': [(ToontownGlobals.NEWYEARS_FIREWORKS, [12, 31, 0, 30, 0], [1, 1, 23, 59, 59])],
        'july4_fireworks': [(ToontownGlobals.JULY4_FIREWORKS, [6, 30, 0, 0, 1], [7, 4, 23, 59, 59])],
        'valentines': [(ToontownGlobals.VALENTINES_DAY, [2, 7, 0, 0, 1], [2, 15, 23, 59, 59])],
        'april_fools': [(ToontownGlobals.APRIL_FOOLS_COSTUMES, [3, 31, 0, 0, 1], [4, 7, 23, 59, 59])],
        'circuit_racing_event': [(ToontownGlobals.CIRCUIT_RACING_EVENT, [5, 21, 0, 0, 1], [5, 24, 23, 59, 59])],
        'jellybean_day': [(ToontownGlobals.JELLYBEAN_DAY, [4, 22, 0, 0, 1], [4, 22, 23, 59, 59])],
        'march_invasion': [(ToontownGlobals.MARCH_INVASION, [3, 14, 0, 0, 1], [3, 15, 23, 59, 59])],
        'victory_party': [(ToontownGlobals.VICTORY_PARTY_HOLIDAY, [7, 21, 0, 0, 1], [8, 17, 23, 59, 59])],
        'election_promotion': [(ToontownGlobals.ELECTION_PROMOTION, [1, 1, 0, 0, 1], [1, 22, 23, 59, 59])],
    }

    @staticmethod
    def runnerFor(holidayId):
        """The server object that runs a holiday while it is on (ported from the original game), or None."""
        from toontown.ai import HolidayEventsAI as E
        from toontown.ai import SillyMeterHolidaysAI
        silly = SillyMeterHolidaysAI.runnerClass(holidayId)
        if silly is not None:
            return silly
        if holidayId in E.HOLIDAY_INVASION_IDS:
            return E.HolidaySuitInvasionManagerAI
        runners = {ToontownGlobals.VALENTINES_DAY: E.ValentinesDayMgrAI,
                   ToontownGlobals.NEWYEARS_FIREWORKS: E.FireworkManagerAI,
                   ToontownGlobals.JULY4_FIREWORKS: E.FireworkManagerAI,
                   ToontownGlobals.COMBO_FIREWORKS: E.FireworkManagerAI,
                   ToontownGlobals.POLAR_PLACE_EVENT: E.PolarPlaceEventMgrAI,
                   ToontownGlobals.RESISTANCE_EVENT: E.ResistanceEventMgrAI,
                   ToontownGlobals.COG_TAKEOVER_EVENT: E.CogTakeoverEventAI,
                   ToontownGlobals.APRIL_FOOLS_COSTUMES: E.AprilFoolsManagerAI}
        if holidayId in runners:
            return runners[holidayId]
        if holidayId == ToontownGlobals.TRICK_OR_TREAT:
            from toontown.ai.TrickOrTreatMgrAI import TrickOrTreatMgrAI
            return TrickOrTreatMgrAI
        if holidayId == ToontownGlobals.WINTER_CAROLING:
            from toontown.ai.WinterCarolingMgrAI import WinterCarolingMgrAI
            return WinterCarolingMgrAI
        if holidayId == ToontownGlobals.BLACK_CAT_DAY:
            from toontown.ai.BlackCatHolidayMgrAI import BlackCatHolidayMgrAI
            return BlackCatHolidayMgrAI
        if holidayId in (ToontownGlobals.FISH_BINGO_NIGHT, ToontownGlobals.SILLY_SATURDAY_BINGO):
            from toontown.fishing.BingoNightHolidayAI import BingoNightHolidayAI
            return BingoNightHolidayAI
        if holidayId in (ToontownGlobals.TROLLEY_HOLIDAY, ToontownGlobals.SILLY_SATURDAY_TROLLEY):
            from toontown.minigame.TrolleyHolidayMgrAI import TrolleyHolidayMgrAI
            return TrolleyHolidayMgrAI
        if holidayId == ToontownGlobals.TROLLEY_WEEKEND:
            from toontown.minigame.TrolleyWeekendMgrAI import TrolleyWeekendMgrAI
            return TrolleyWeekendMgrAI
        if holidayId in (ToontownGlobals.CIRCUIT_RACING, ToontownGlobals.CIRCUIT_RACING_EVENT, ToontownGlobals.SILLY_SATURDAY_CIRCUIT):
            from toontown.racing.RaceManagerAI import CircuitRaceHolidayMgr
            return CircuitRaceHolidayMgr
        if holidayId == ToontownGlobals.KART_RECORD_DAILY_RESET:
            from toontown.racing.RaceManagerAI import KartRecordDailyResetter
            return KartRecordDailyResetter
        if holidayId == ToontownGlobals.KART_RECORD_WEEKLY_RESET:
            from toontown.racing.RaceManagerAI import KartRecordWeeklyResetter
            return KartRecordWeeklyResetter
        if holidayId == ToontownGlobals.ROAMING_TRIALER_WEEKEND:
            from toontown.ai.RoamingTrialerWeekendMgrAI import RoamingTrialerWeekendMgrAI
            return RoamingTrialerWeekendMgrAI
        if holidayId == ToontownGlobals.SILLY_TEST:
            from toontown.ai.HolidayRepeaterAI import HolidayRepeaterAI
            return HolidayRepeaterAI
        return None

    def __init__(self, air):
        self.air = air
        self.currentHolidays = {}      # holiday id -> the object that runs it (or None); the id being a key is what the game code checks
        self.forced = {}               # holiday id -> True/False, set by staff with a magic word until the server restarts

    def forceHoliday(self, holidayId, on):
        """A magic word turns a holiday on or off in this district (None goes back to the schedule)."""
        if on is None:
            self.forced.pop(holidayId, None)
        else:
            self.forced[holidayId] = bool(on)
        self.update()

    def isHolidayRunning(self, holidayId):
        return holidayId in self.currentHolidays

    def getCurPhase(self, holidayId):
        """The phase a phased holiday (Silly Meter, the Zeros, street props helping in battle) is in, or -1."""
        runner = self.currentHolidays.get(holidayId)
        return runner.getCurPhase() if runner is not None and hasattr(runner, 'getCurPhase') else -1

    def forcePhase(self, holidayId, newPhase):
        """Force a phased holiday to go to a new phase. Returns True if successful."""
        runner = self.currentHolidays.get(holidayId)
        if runner is not None and hasattr(runner, 'forcePhase'):
            return runner.forcePhase(newPhase)
        return False

    # ---- the Silly Meter story and the street props (see SillyMeterHolidaysAI)
    def sillyStart(self):
        from toontown.ai import SillyMeterHolidaysAI
        return SillyMeterHolidaysAI.parseStart(GameConfig.get('silly_meter_start', None))

    def sillyIds(self, now):
        from toontown.ai import SillyMeterHolidaysAI as S
        storyStart = self.sillyStart()
        ids = set(S.storyIds(now, storyStart))
        for holidayId in S.PROP_BUFFS:
            if S.propsTimes(holidayId, now, storyStart, GameConfig.get('silly_props', None)) is not None:
                ids.add(holidayId)
        return ids

    def phaseTimes(self, holidayId):
        """(start, end, phase dates) for a phased holiday that is starting now. A holiday a magic word forces on outside the story
        starts at its first phase now (street props: helping)."""
        from toontown.ai import SillyMeterHolidaysAI as S
        now = datetime.datetime.today()
        storyStart = self.sillyStart()
        if holidayId in S.PROP_BUFFS:
            return S.propsTimes(holidayId, now, storyStart, GameConfig.get('silly_props', None)) or S.propsTimes(holidayId, now, None, 'on')
        if storyStart is not None:
            start, end, phases = S.storyTimes(holidayId, storyStart)
            if start <= now < end:
                return start, end, phases
        return S.storyTimes(holidayId, now - (S.STORY[holidayId][0] - S.STORY_START))

    def isMoreXpHolidayRunning(self):
        return ToontownGlobals.MORE_XP_HOLIDAY in self.currentHolidays

    # Holidays that run in a stretch of the week, in the players' time rather than the server's (the server's clock is UTC, which ended the
    # weekend on Sunday afternoon for the Americas): name -> (first weekday, hour, last weekday, hour), Monday is 0. The stretch may wrap over
    # the end of the week. Jellybean weekend: Friday 6 PM to Monday noon, US Central time.
    WINDOWS = {'jellybean_days': (4, 18, 0, 12)}
    WINDOW_ZONE = 'America/Chicago'

    @staticmethod
    def inWindow(now, window):
        """True when the datetime `now` (already in the window's time zone) is inside the weekly stretch."""
        first, firstHour, last, lastHour = window
        minute = now.weekday() * 1440 + now.hour * 60 + now.minute
        start, end = first * 1440 + firstHour * 60, last * 1440 + lastHour * 60
        return start <= minute < end if start < end else (minute >= start or minute < end)

    @classmethod
    def windowNow(cls):
        """The current time in the zone the weekly windows use."""
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo(cls.WINDOW_ZONE))

    @classmethod
    def scheduledIds(cls, today, setting=lambda name: None, now=None):
        """The holiday ids that are on for this date (a datetime.date). setting(name) gives 'auto', 'on', 'off' (or None for the holiday's default).
        `now` is the time in WINDOW_ZONE; the holidays in WINDOWS go by it (without it they fall back to their weekdays)."""
        ids = []
        for name, (holidayIds, first, last, weekdays) in sorted(cls.SCHEDULE.items()):
            raw = setting(name)
            mode = str(raw or 'auto').lower()
            if mode == 'auto' and name in cls.DEFAULT_OFF and raw is None:
                mode = 'off'
            day = (today.month, today.day)
            inRange = first <= day <= last if first <= last else (day >= first or day <= last)
            if name in cls.WINDOWS and now is not None:
                dayOk = cls.inWindow(now, cls.WINDOWS[name])
            else:
                dayOk = weekdays is None or today.weekday() in weekdays
            if mode == 'on' or (mode != 'off' and inRange and dayOk):
                ids.extend(holidayIds)
        return sorted(set(ids))

    @classmethod
    def _isSettingEnabled(cls, name, setting):
        raw = setting(name)
        mode = str(raw or 'auto').lower()
        if mode == 'auto' and name in cls.DEFAULT_OFF and raw is None:
            return False
        return mode != 'off'

    @classmethod
    def timedIds(cls, now, setting=lambda name: 'auto'):
        """Sub-day scheduled holiday ids for datetime `now` (Silly Saturday 2-hour rotations and daily/weekly kart record resets)."""
        ids = []
        sillySatMode = str(setting('silly_saturday') or 'auto').lower()
        if sillySatMode == 'on' or (sillySatMode != 'off' and now.weekday() == 5):
            slot = (now.hour % 6) // 2
            ids.append((
                ToontownGlobals.SILLY_SATURDAY_BINGO,
                ToontownGlobals.SILLY_SATURDAY_CIRCUIT,
                ToontownGlobals.SILLY_SATURDAY_TROLLEY,
            )[slot])
        resetMode = str(setting('kart_record_reset') or 'auto').lower()
        if resetMode != 'off':
            if now.hour == 0 and 24 <= now.minute < 26:
                ids.append(ToontownGlobals.KART_RECORD_DAILY_RESET)
            if now.weekday() == 0 and now.hour == 0 and 26 <= now.minute < 28:
                ids.append(ToontownGlobals.KART_RECORD_WEEKLY_RESET)
        return ids

    def syncCalendarHolidays(self, setting=lambda name: GameConfig.get(name, None)):
        """Build and publish the Events Calendar holidays to NewsManagerAI when changed."""
        news = getattr(self.air, 'newsManager', None)
        if news is None:
            return
        weekly = []
        for name, entry in sorted(self.CALENDAR_WEEKLY.items()):
            if self._isSettingEnabled(name, setting):
                weekly.append(entry)
        yearly = []
        for name, entries in sorted(self.CALENDAR_YEARLY.items()):
            if self._isSettingEnabled(name, setting):
                yearly.extend(entries)
        oncely, multipleStart = [], []
        storyStart = self.sillyStart()
        if storyStart is not None:
            from toontown.ai import SillyMeterHolidaysAI
            oncely, multipleStart = SillyMeterHolidaysAI.storyCalendarEntries(storyStart)
        snapshot = (
            tuple(weekly),
            tuple((h, tuple(s), tuple(e)) for h, s, e in yearly),
            tuple((h, tuple(s), tuple(e)) for h, s, e in oncely),
            tuple((h, tuple((tuple(s), tuple(e)) for s, e in pairs)) for h, pairs in multipleStart),
        )
        if snapshot == getattr(self, '_lastCalendarSnapshot', None):
            return
        self._lastCalendarSnapshot = snapshot
        news.clearCalendarHolidays()
        for holidayId, dayOfWeek in weekly:
            news.addWeeklyCalendarHoliday(holidayId, dayOfWeek)
        for holidayId, startTime, endTime in yearly:
            news.addYearlyCalendarHoliday(holidayId, startTime, endTime)
        for holidayId, startTime, endTime in oncely:
            news.addOncelyCalendarHoliday(holidayId, startTime, endTime)
        for holidayId, startAndEndList in multipleStart:
            news.addMultipleStartHoliday(holidayId, startAndEndList)
        news.sendAllCalendarHolidays()

    # ---- running it
    def start(self):
        """Call once the district's news manager exists."""
        self.update()
        taskMgr.doMethodLater(self.CHECK_EVERY, self.__tick, 'holidayCheck')

    def stop(self):
        taskMgr.remove('holidayCheck')

    def __tick(self, task):
        try:
            self.update()
        except Exception:
            self.notify.warning('could not update the holidays: ' + traceback.format_exc())
        return task.again

    def update(self, today=None, now=None):
        if now is None:
            curDt = datetime.datetime.today()
            if today is not None:
                curDt = datetime.datetime.combine(today, curDt.time())
        else:
            curDt = now
        today = today or curDt.date()
        try:
            winNow = self.windowNow()
        except Exception:
            winNow = None          # no time zone data: the weekly holidays fall back to the server's weekdays
            self.notify.warning('no time zone for the weekly holidays: ' + traceback.format_exc())
        setting = lambda name: GameConfig.get(name, None)
        wanted = set(self.scheduledIds(today, setting, winNow))
        wanted |= set(self.timedIds(curDt, setting))
        wanted |= self.sillyIds(curDt)
        storyStart = self.sillyStart()
        if storyStart != getattr(self, 'lastSillyStart', None):
            # the story's start date changed: restart its holidays so their phase managers get the new dates
            from toontown.ai import SillyMeterHolidaysAI as S
            if hasattr(self, 'lastSillyStart'):
                for holidayId in [h for h in self.currentHolidays if h in S.STORY]:
                    runner = self.currentHolidays.pop(holidayId)
                    if runner is not None:
                        runner.stop()
                    self.notify.info('holiday %d ended (the Silly Meter story start changed)' % holidayId)
            self.lastSillyStart = storyStart
        if not getattr(self, 'checkedEventState', False):
            self.checkedEventState = True       # an event that was running when this district last stopped comes back (see CogTakeoverEventAI.pendingState)
            try:
                from toontown.ai.HolidayEventsAI import CogTakeoverEventAI
                if CogTakeoverEventAI.pendingState(self.air) is not None:
                    self.forced[ToontownGlobals.COG_TAKEOVER_EVENT] = True
            except Exception:
                self.notify.warning('could not look for a saved takeover event: ' + traceback.format_exc())
        wanted |= {h for h, on in self.forced.items() if on}
        wanted -= {h for h, on in self.forced.items() if not on}
        self._updating = True
        try:
            if wanted != set(self.currentHolidays):
                for holidayId in sorted(set(self.currentHolidays) - wanted):
                    runner = self.currentHolidays.pop(holidayId, None)
                    if runner is not None:
                        try:
                            runner.stop()
                        except Exception:
                            self.notify.warning('could not stop holiday %d: %s' % (holidayId, traceback.format_exc()))
                    self.notify.info('holiday %d ended' % holidayId)
                for holidayId in sorted(wanted - set(self.currentHolidays)):
                    runner = None
                    try:
                        cls = self.runnerFor(holidayId)
                        if cls is not None:
                            runner = cls(self.air, holidayId)
                            runner.start()
                    except Exception:
                        runner = None
                        self.notify.warning('could not start holiday %d: %s' % (holidayId, traceback.format_exc()))
                    self.currentHolidays[holidayId] = runner
                    self.notify.info('holiday %d started' % holidayId)
                news = getattr(self.air, 'newsManager', None)
                if news is not None:
                    news.d_setHolidayIdList(sorted(self.currentHolidays))
            self.syncCalendarHolidays(setting)
        finally:
            self._updating = False
