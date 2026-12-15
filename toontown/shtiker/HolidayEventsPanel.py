"""Display a Holiday Events view supplied by the owning Toon's controller."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Tuple

from direct.gui.DirectGui import DirectButton, DirectFrame, DirectLabel
from direct.gui import DirectGuiGlobals as DGG
from panda3d.core import TextNode
from toontown.ai.HollyJollyGlobals import CARDS, DESCRIPTION, TITLE, ItemState, Window


INK = (0.14, 0.18, 0.26, 1)
PAPER = (0.98, 0.95, 0.83, 1)
CARD = (1, 0.99, 0.92, 1)
TAB = (0.82, 0.89, 0.96, 1)
SELECTED = (0.99, 0.82, 0.37, 1)
STATES = {
    'Locked': (0.32, 0.35, 0.42, 1),
    'Available': (0.13, 0.34, 0.23, 1),
    'Claimed': (0.25, 0.27, 0.53, 1),
    'Outstanding': (0.55, 0.29, 0.08, 1),
}
IMAGES = 'phase_4/maps/holiday-event-preview/'


@dataclass(frozen=True)
class HolidayTierView:
    tierId: int
    goal: int
    state: str
    canClaim: bool
    items: Tuple[Tuple[str, str, str], ...]  # Name, bundled image key, delivery state.


@dataclass(frozen=True)
class HolidayEventView:
    eventId: int
    title: str
    description: str
    dates: str
    golf: int
    races: int
    milestoneText: str
    windowText: str
    tiers: Tuple[HolidayTierView, ...]
    calendarDates: Tuple[date, date, date]


def _nthSunday(year, month, n):
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def centralTime(timestamp):
    """US Central time (CST, or CDT while daylight saving applies) for a Unix timestamp, plus its name.

    The event window is announced in Central time, so the events page shows Central dates no matter where the
    player is or what clock the game server runs on. Computed from the US rules, so no time zone data is needed.
    """
    utc = datetime.fromtimestamp(timestamp, timezone.utc).replace(tzinfo=None)
    # Daylight saving starts at 2:00 CST on the second Sunday of March and ends at 2:00 CDT on the first Sunday of
    # November, which are 08:00 and 07:00 UTC.
    begins = datetime.combine(_nthSunday(utc.year, 3, 2), datetime.min.time()) + timedelta(hours=8)
    ends = datetime.combine(_nthSunday(utc.year, 11, 1), datetime.min.time()) + timedelta(hours=7)
    if begins <= utc < ends:
        return utc - timedelta(hours=5), 'CDT'
    return utc - timedelta(hours=6), 'CST'


def buildHolidayView(eventId, windowState, start, end, deadline, golf, races, wireTiers):
    if not eventId:
        return None
    state = Window(windowState)
    windowText = {Window.UPCOMING: 'Coming soon', Window.EARNING: 'Earning open',
                  Window.CLAIMING: 'Claim period', Window.CLOSED: 'Claims closed'}[state]
    central = [centralTime(t) for t in (start, end - 1, deadline - 1)]
    calendarDates = tuple(local.date() for local, _ in central)
    startDate, endDate, claimDate = (day.strftime('%b %d, %Y') for day in calendarDates)
    dates = f'Earn {startDate} - {endDate}  |  Claim by {claimDate} {central[2][1]}'
    total = golf + races
    goal = next((tier[1] for tier in wireTiers if total < tier[1]), None)
    milestone = 'All milestones reached' if goal is None else f'Next milestone: {total} / {goal}'
    tiers = []
    for tierId, threshold, canClaim, units in wireTiers:
        cards = {}
        for _, cardId, status in units:
            if cardId in CARDS:
                cards.setdefault(cardId, set()).add(ItemState(status))
        items = []
        for cardId, statuses in cards.items():
            if statuses == {ItemState.DELIVERED}:
                itemText = 'Delivered'
            elif ItemState.PENDING in statuses or ItemState.DELIVERED in statuses:
                itemText = 'Outstanding'
            elif ItemState.AVAILABLE in statuses and state != Window.CLOSED:
                itemText = 'Available'
            else:
                itemText = 'Closed' if state == Window.CLOSED else 'Locked'
            items.append((*CARDS[cardId][:2], itemText))
        states = {item[2] for item in items}
        if states == {'Delivered'}:
            tierState = 'Claimed'
        elif 'Outstanding' in states or 'Delivered' in states:
            tierState = 'Outstanding'
        else:
            tierState = 'Available' if canClaim else ('Closed' if state == Window.CLOSED else 'Locked')
        tiers.append(HolidayTierView(tierId, threshold, tierState, canClaim, tuple(items)))
    return HolidayEventView(eventId, TITLE, DESCRIPTION, dates, golf, races, milestone, windowText, tuple(tiers),
                            calendarDates)


def label(parent, text, x, z, size=0.047, **style):
    return DirectLabel(parent=parent, relief=None, pos=(x, 0, z),
                       text=text, text_scale=size, text_fg=style.pop('text_fg', INK), **style)


def button(parent, text, x, z, halfWidth, command, **options):
    return DirectButton(
        parent=parent, pos=(x, 0, z), text=text, text_scale=0.053,
        text_pos=(0, -0.017), text_fg=INK, relief=DGG.RAISED, pressEffect=0,
        frameSize=(-halfWidth, halfWidth, -0.056, 0.056), borderWidth=(0.007, 0.007),
        frameColor=(TAB, SELECTED, (0.90, 0.95, 1, 1), SELECTED),
        command=command, **options,
    )


class HolidayEventsPanel(DirectFrame):
    def __init__(self, parent, view, requestClaim=None):
        DirectFrame.__init__(self, parent=parent, frameColor=PAPER,
                             frameSize=(-0.855, 0.855, -0.69, 0.70))
        self.view = None
        self.selected = None
        self.header = None
        self.content = None
        self.preview = None
        self.claimButton = None
        self.claimPending = False
        self.setView(view, requestClaim)

    def setView(self, view, requestClaim):
        self.closePreview()
        if self.view is None or view is None or self.view.eventId != view.eventId:
            self.selected = None
        self.view = view
        self.requestClaim = requestClaim
        self.claimPending = False
        if self.header is not None:
            self.header.destroy()
        self.header = DirectFrame(parent=self, relief=None)
        if view is not None:
            label(self.header, view.title, 0, 0.59, 0.080)
            label(self.header, view.description, 0, 0.498, 0.050)
            label(self.header, view.dates, 0, 0.430, 0.041)
            counts = f'Golf: {view.golf}     Racing: {view.races}     Total: {view.golf + view.races} activities'
            label(self.header, counts, 0, 0.345, 0.056)
            label(self.header, view.milestoneText, -0.80, 0.232, 0.052, text_align=TextNode.ALeft)
            label(self.header, view.windowText, 0.80, 0.232, 0.052, text_align=TextNode.ARight)
        self.showRewards()

    def selectTier(self, tierId):
        self.selected = tierId
        self.showRewards()

    def sendClaimRequest(self, tierId):
        self.claimPending = True
        self.claimButton['state'] = DGG.DISABLED
        self.requestClaim(self.view.eventId, tierId)

    def showRewards(self):
        self.closePreview()
        if self.content is not None:
            self.content.destroy()
        self.content = DirectFrame(parent=self, relief=None)
        self.claimButton = None
        if self.view is None or not self.view.tiers:
            label(self.content, 'No holiday event is active.', 0, 0.1, 0.068)
            return

        tiers = self.view.tiers
        selected = next((tier for tier in tiers if tier.tierId == self.selected), tiers[0])
        self.selected = selected.tierId
        for index, tier in enumerate(tiers):
            tab = button(self.content, f'Tier {index + 1}  /  {tier.goal}',
                         (index - (len(tiers) - 1) / 2) * 0.54,
                         0.123, 0.25, self.selectTier, extraArgs=[tier.tierId])
            if tier is selected:
                tab['state'] = DGG.DISABLED
        self.showTier(selected, tiers.index(selected) + 1)

    def showTier(self, tier, number):
        top = 0.003
        label(self.content, f'Tier {number}  /  {tier.goal} activities  /  {tier.state}',
              -0.73, top - 0.016, 0.050, text_align=TextNode.ALeft, text_fg=STATES.get(tier.state, INK))
        self.claimButton = button(self.content, 'Claim Rewards', 0.527, top, 0.20,
                                  self.sendClaimRequest, extraArgs=[tier.tierId])
        if self.claimPending or not tier.canClaim or self.requestClaim is None:
            self.claimButton['state'] = DGG.DISABLED
            self.claimButton['frameColor'] = ((0.83, 0.83, 0.81, 1),) * 4
        for index, (name, image, status) in enumerate(tier.items):
            x = (index % 2 - 0.5) * 0.765
            z = top - 0.168 - (index // 2) * 0.205
            tile = DirectButton(
                parent=self.content, pos=(x, 0, z), relief=DGG.FLAT, pressEffect=0,
                frameSize=(-0.366, 0.366, -0.094, 0.094), frameColor=CARD,
                image=IMAGES + image + '.png', image_pos=(-0.266, 0, 0),
                image_scale=(0.091, 1, 0.091), text=name, text_pos=(-0.157, 0.034),
                text_align=TextNode.ALeft, text_wordwrap=9.7, text_scale=0.049, text_fg=INK,
                command=self.openPreview, extraArgs=[name, image],
            )
            label(tile, status, -0.157, -0.066, 0.034, text_align=TextNode.ALeft,
                  text_fg=STATES.get(status, INK))

    def openPreview(self, name, image):
        self.closePreview()
        self.header.hide()
        self.content.hide()
        self.preview = DirectFrame(parent=self, relief=DGG.RAISED, frameColor=PAPER,
                                   frameSize=(-0.82, 0.82, -0.67, 0.68), sortOrder=2)
        label(self.preview, name, 0, 0.548, 0.066, text_wordwrap=22)
        DirectLabel(parent=self.preview, relief=None, image=IMAGES + image + '.png',
                    pos=(0, 0, -0.035), image_scale=(0.43, 1, 0.43))
        button(self.preview, 'Close', 0, -0.55, 0.25, self.closePreview)

    def closePreview(self):
        if self.preview is not None:
            self.preview.destroy()
            self.preview = None
            self.header.show()
            self.content.show()
