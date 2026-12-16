"""Repeats a sequence of test holidays and phases (used by ToontownGlobals.SILLY_TEST)."""
from direct.directnotify import DirectNotifyGlobal
from direct.task import Task
from toontown.ai import HolidayBaseAI
from toontown.toonbase import ToontownGlobals as TG

scaleFactor = 12
restartWaitTime = 60
aiInitTime = 2.5

SILLY_TEST_HOLIDAYS = {
    TG.SILLYMETER_HOLIDAY: [60, 90, 110, 150, 190, 200, 220, 240, 260, 290, 310, 320, 330, 340, 420, 610, 620],
    TG.SILLY_CHATTER_ONE: [60, 195],
    TG.SILLY_CHATTER_TWO: [200, 235],
    TG.SILLY_CHATTER_THREE: [240, 325],
    TG.SILLY_CHATTER_FOUR: [330, 610],
    TG.HYDRANT_ZERO_HOLIDAY: [0, 20, 50, 100, 130, 160, 250, 325],
    TG.MAILBOX_ZERO_HOLIDAY: [30, 80, 140, 180, 230, 270, 300, 325],
    TG.TRASHCAN_ZERO_HOLIDAY: [10, 40, 70, 120, 170, 210, 280, 325],
    TG.SILLY_SURGE_HOLIDAY: [60, 340],
    TG.HYDRANTS_BUFF_BATTLES: [330, 350],
    TG.MAILBOXES_BUFF_BATTLES: [330, 420],
    TG.TRASHCANS_BUFF_BATTLES: [330, 420],
    TG.DOWN_SIZER_INVASION: [360, 369],
    TG.MOVER_AND_SHAKER_INVASION: [370, 379],
    TG.DOUBLETALKER_INVASION: [380, 389],
    TG.YES_MAN_INVASION: [390, 399],
    TG.PENNY_PINCHER_INVASION: [400, 409],
    TG.TIGHTWAD_INVASION: [410, 419],
    TG.TELEMARKETER_INVASION: [430, 439],
    TG.HEADHUNTER_INVASION: [440, 449],
    TG.SPINDOCTOR_INVASION: [450, 459],
    TG.MONEYBAGS_INVASION: [460, 469],
    TG.TWOFACES_INVASION: [470, 479],
    TG.NAME_DROPPER_INVASION: [480, 489],
    TG.MICROMANAGER_INVASION: [490, 499],
    TG.NUMBER_CRUNCHER_INVASION: [500, 509],
    TG.AMBULANCE_CHASER_INVASION: [510, 519],
    TG.MINGLER_INVASION: [520, 529],
    TG.LOANSHARK_INVASION: [530, 539],
    TG.CORPORATE_RAIDER_INVASION: [540, 549],
    TG.LEGAL_EAGLE_INVASION: [550, 559],
    TG.MR_HOLLYWOOD_INVASION: [560, 569],
    TG.ROBBER_BARON_INVASION: [570, 579],
    TG.BIG_WIG_INVASION: [580, 589],
    TG.BIG_CHEESE_INVASION: [590, 599],
}


class HolidayRepeaterAI(HolidayBaseAI.HolidayBaseAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('HolidayRepeaterAI')

    def __init__(self, air, holidayId, testHolidays=None):
        HolidayBaseAI.HolidayBaseAI.__init__(self, air, holidayId)
        self.testHolidays = dict(SILLY_TEST_HOLIDAYS if testHolidays is None else testHolidays)
        self.testHolidayStates = {}
        self.active = False
        self._taskNames = set()

    def _schedule(self, delay, func, name, extraArgs=None):
        taskMgr.remove(name)
        self._taskNames.add(name)
        taskMgr.doMethodLater(delay, func, name, extraArgs=extraArgs or [])

    def _sendSystemMessage(self, msg):
        news = getattr(self.air, 'newsManager', None)
        if news is not None:
            news.sendSystemMessage(msg)

    def start(self):
        self.active = True
        if not hasattr(self.air, 'holidayManager') or self.air.holidayManager is None:
            self.notify.warning('holidayManager not yet created')
            self._schedule(restartWaitTime, self.startLoop, 'WaitForAir')
            return
        self._schedule(aiInitTime, self.startLoop, 'WaitForAir')

    def startLoop(self, task=None):
        if not self.active:
            return Task.done
        self._beginCycle()
        return Task.done

    def _beginCycle(self):
        if not self.active:
            return
        mgr = getattr(self.air, 'holidayManager', None)
        if mgr is None:
            self._schedule(restartWaitTime, self.startLoop, 'WaitForAir')
            return
        for holiday in self.testHolidays:
            if mgr.isHolidayRunning(holiday):
                mgr.forceHoliday(holiday, False)
            self.testHolidayStates[holiday] = -1
            times = self.testHolidays[holiday]
            if not times:
                continue
            nextStepIn = times[0]
            self._schedule(
                nextStepIn * scaleFactor,
                self.handleNewHolidayState,
                'testHoliday_' + str(holiday),
                extraArgs=[holiday],
            )

    def handleNewHolidayState(self, holiday, task=None):
        if not self.active:
            return Task.done
        mgr = getattr(self.air, 'holidayManager', None)
        if mgr is None:
            return Task.done
        times = self.testHolidays.get(holiday)
        if not times:
            return Task.done
        nextStepIn = -1
        curState = self.testHolidayStates.get(holiday, -1) + 1
        self.testHolidayStates[holiday] = curState
        if curState == 0:
            if mgr.isHolidayRunning(holiday):
                mgr.forceHoliday(holiday, False)
            self.notify.debug('Starting holiday: %s' % holiday)
            self._sendSystemMessage('Holiday %s started' % holiday)
            mgr.forceHoliday(holiday, True)
            if len(times) > 1:
                nextStepIn = times[1] - times[0]
        elif curState + 1 >= len(times):
            self.notify.debug('Ending holiday: %s' % holiday)
            self._sendSystemMessage('Holiday %s ended' % holiday)
            mgr.forceHoliday(holiday, False)
            self.testHolidayStates[holiday] = -1
        else:
            self.notify.debug('Forcing holiday: %s to phase: %s' % (holiday, curState))
            self._sendSystemMessage('Holiday %s is in phase %s' % (holiday, curState))
            mgr.forcePhase(holiday, curState)
            nextStepIn = times[curState + 1] - times[curState]

        if nextStepIn == -1:
            if all(state == -1 for state in self.testHolidayStates.values()):
                self.notify.debug('Finished holiday cycle')
                self._sendSystemMessage('Holiday cycle complete: %s' % self.holidayId)
                self._schedule(restartWaitTime, self.startLoop, 'RepeatHolidays')
        else:
            self._schedule(
                nextStepIn * scaleFactor,
                self.handleNewHolidayState,
                'testHoliday_' + str(holiday),
                extraArgs=[holiday],
            )
        return Task.done

    def stop(self):
        self.active = False
        for name in list(self._taskNames):
            taskMgr.remove(name)
        self._taskNames.clear()
        mgr = getattr(self.air, 'holidayManager', None)
        if mgr is not None:
            changed = False
            for holiday in self.testHolidays:
                if hasattr(mgr, 'forced') and holiday in mgr.forced:
                    mgr.forced.pop(holiday, None)
                    changed = True
            if changed and not getattr(mgr, '_updating', False):
                mgr.update()
