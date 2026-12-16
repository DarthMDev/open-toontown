"""Display a Holiday Events view supplied by the owning Toon's controller."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Tuple

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame, DirectLabel, DirectWaitBar
from panda3d.core import (
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexReader,
    GeomVertexWriter,
    NodePath,
    TextNode,
)
from toontown.ai.HollyJollyGlobals import CARDS, DESCRIPTION, TITLE, ItemState, Window
from toontown.shtiker.HolidayRewardPreview import RewardPreview3D
from toontown.toonbase import ToontownGlobals


INK = (0.14, 0.18, 0.26, 1)
STATES = {
    'Locked': (0.32, 0.35, 0.42, 1),
    'Available': (0.13, 0.34, 0.23, 1),
    'Claimed': (0.25, 0.27, 0.53, 1),
    'Outstanding': (0.55, 0.29, 0.08, 1),
    'Closed': (0.32, 0.35, 0.42, 1),
}
IMAGES = 'phase_4/maps/holiday-event-preview/'

TIER_IDLE_COLOR = (0.56, 0.78, 0.98, 1)
TIER_DOWN_COLOR = (1.0, 0.84, 0.25, 1)
TIER_ROLL_COLOR = (0.72, 0.88, 1.0, 1)
TIER_ACTIVE_COLOR = (1.0, 0.87, 0.28, 1)

CARD_IDLE_COLOR = (1.0, 0.98, 0.86, 1)
CARD_DOWN_COLOR = (1.0, 0.90, 0.45, 1)
CARD_ROLL_COLOR = (1.0, 1.0, 0.94, 1)
STAGE_COLOR = (255 / 255.0, 236 / 255.0, 0.0, 1)

BAR_FRAME_COLOR = (0.98, 0.94, 0.72, 1)
BAR_FILL_COLOR = (0.35, 0.80, 0.35, 1)
BAR_COMPLETE_COLOR = (1.0, 0.86, 0.18, 1)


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


def _findGuiImage(gui, name):
    if gui is None or gui.isEmpty():
        return None
    node = gui.find('**/' + name)
    return None if node.isEmpty() else node


def _makeNineSlice(sourceNode, width, height, uFrac=0.24, vFrac=0.28):
    """Build a 9-sliced NodePath from a quad GUI element so rounded corners never stretch."""
    if sourceNode is None or sourceNode.isEmpty():
        return None
    srcGeomNode = sourceNode.node()
    if not srcGeomNode.isGeomNode() or srcGeomNode.getNumGeoms() == 0:
        return None
    vdata = srcGeomNode.getGeom(0).getVertexData()
    vReader = GeomVertexReader(vdata, 'vertex')
    tReader = GeomVertexReader(vdata, 'texcoord')
    pts = []
    while not vReader.isAtEnd() and not tReader.isAtEnd():
        v = vReader.getData3()
        t = tReader.getData2()
        pts.append((v.x, v.z, t.x, t.y))
    if len(pts) < 4:
        return None

    minX = min(p[0] for p in pts)
    maxX = max(p[0] for p in pts)
    minZ = min(p[1] for p in pts)
    maxZ = max(p[1] for p in pts)
    natW = maxX - minX
    natH = maxZ - minZ
    if natW <= 0 or natH <= 0:
        return None

    midX = (minX + maxX) * 0.5
    midZ = (minZ + maxZ) * 0.5
    leftU = [p[2] for p in pts if p[0] <= midX]
    rightU = [p[2] for p in pts if p[0] > midX]
    botV = [p[3] for p in pts if p[1] <= midZ]
    topV = [p[3] for p in pts if p[1] > midZ]
    if not leftU or not rightU or not botV or not topV:
        return None
    uL = sum(leftU) / len(leftU)
    uR = sum(rightU) / len(rightU)
    vB = sum(botV) / len(botV)
    vT = sum(topV) / len(topV)

    bx = min(natW * uFrac, width * 0.45)
    bz = min(natH * vFrac, height * 0.45)
    xs = (-width * 0.5, -width * 0.5 + bx, width * 0.5 - bx, width * 0.5)
    zs = (-height * 0.5, -height * 0.5 + bz, height * 0.5 - bz, height * 0.5)
    us = (uL, uL + (uR - uL) * uFrac, uR - (uR - uL) * uFrac, uR)
    vs = (vB, vB + (vT - vB) * vFrac, vT - (vT - vB) * vFrac, vT)

    outData = GeomVertexData('nine-slice', GeomVertexFormat.getV3t2(), Geom.UHStatic)
    outData.setNumRows(16)
    posWriter = GeomVertexWriter(outData, 'vertex')
    uvWriter = GeomVertexWriter(outData, 'texcoord')
    for z, v in zip(zs, vs):
        for x, u in zip(xs, us):
            posWriter.addData3f(x, 0, z)
            uvWriter.addData2f(u, v)

    tris = GeomTriangles(Geom.UHStatic)
    for r in range(3):
        for c in range(3):
            bl = r * 4 + c
            br = bl + 1
            tl = bl + 4
            tr = tl + 1
            tris.addVertices(tl, bl, br)
            tris.addVertices(tl, br, tr)

    geom = Geom(outData)
    geom.addPrimitive(tris)
    geomNode = GeomNode(sourceNode.getName() + '_9slice')
    geomNode.addGeom(geom)
    geomNode.setGeomState(0, srcGeomNode.getGeomState(0))
    np = NodePath(geomNode)
    np.setState(sourceNode.getState())
    return np


def _sliceImages(nodes, width, height):
    return tuple(_makeNineSlice(node, width, height) for node in nodes)


class HolidayEventsPanel(DirectFrame):
    def __init__(self, parent, view, requestClaim=None):
        DirectFrame.__init__(self, parent=parent, relief=None)
        self.view = None
        self.selected = None
        self.header = None
        self.content = None
        self.preview = None
        self.previewModel = None
        self.tilePreviews = []
        self.claimButton = None
        self.claimPending = False
        self._destroyed = False
        self._loadGuiModels()
        self.setView(view, requestClaim)

    def _loadGuiModels(self):
        self._invGui = loader.loadModel('phase_3.5/models/gui/inventory_gui', okMissing=True)
        self._quitGui = loader.loadModel('phase_3/models/gui/quit_button', okMissing=True)
        invUp = _findGuiImage(self._invGui, 'InventoryButtonUp')
        invDown = _findGuiImage(self._invGui, 'InventoryButtonDown')
        invRoll = _findGuiImage(self._invGui, 'InventoryButtonRollover')
        self._tierImages = _sliceImages((invUp, invDown, invRoll, invDown), 0.48, 0.11)
        self._cardImages = _sliceImages((invUp, invDown, invRoll, invUp), 0.732, 0.20)
        self._thumbStageImage = _makeNineSlice(invUp, 0.172, 0.172)
        self._modalStageImage = _makeNineSlice(invUp, 0.90, 0.66)
        self._quitImages = (
            _findGuiImage(self._quitGui, 'QuitBtn_UP'),
            _findGuiImage(self._quitGui, 'QuitBtn_DN'),
            _findGuiImage(self._quitGui, 'QuitBtn_RLVR'),
            _findGuiImage(self._quitGui, 'QuitBtn_UP'),
        )

    def _unloadGuiModels(self):
        for attr in ('_invGui', '_quitGui', '_thumbStageImage', '_modalStageImage'):
            node = getattr(self, attr, None)
            if node is not None and not node.isEmpty():
                node.removeNode()
            setattr(self, attr, None)
        for attr in ('_tierImages', '_cardImages'):
            for node in getattr(self, attr, ()):
                if node is not None and not node.isEmpty():
                    node.removeNode()
            setattr(self, attr, (None, None, None, None))
        self._quitImages = (None, None, None, None)

    def _makeQuitButton(self, parent, text, x, z, imageScale, command, extraArgs=()):
        hasArt = all(img is not None for img in self._quitImages)
        return DirectButton(
            parent=parent, pos=(x, 0, z),
            relief=None if hasArt else DGG.RAISED,
            image=self._quitImages if hasArt else None,
            image_scale=(imageScale, 1, 1.0),
            image3_color=(0.72, 0.70, 0.58, 0.65),
            frameSize=None if hasArt else (-0.21 * imageScale, 0.21 * imageScale, -0.055, 0.055),
            text=text, text_scale=0.050, text_pos=(0, -0.015),
            text_fg=INK, text3_fg=(0.45, 0.45, 0.45, 0.75),
            command=command, extraArgs=list(extraArgs),
        )

    def _makeTierTab(self, parent, text, x, z, command, extraArgs=()):
        hasArt = all(img is not None for img in self._tierImages)
        return DirectButton(
            parent=parent, pos=(x, 0, z), relief=None if hasArt else DGG.RAISED, pressEffect=0,
            image=self._tierImages if hasArt else None,
            image_scale=1.0,
            image0_color=TIER_IDLE_COLOR,
            image1_color=TIER_DOWN_COLOR,
            image2_color=TIER_ROLL_COLOR,
            image3_color=TIER_ACTIVE_COLOR,
            frameSize=(-0.24, 0.24, -0.055, 0.055),
            text=text, text_scale=0.049, text_pos=(0, -0.016),
            text_fg=INK, text3_fg=(0.18, 0.10, 0.0, 1),
            command=command, extraArgs=list(extraArgs),
        )

    def _clearTilePreviews(self):
        for preview in self.tilePreviews:
            preview.destroy()
        self.tilePreviews.clear()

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
            label(self.header, view.title, 0, 0.60, 0.092)
            label(self.header, view.description, 0, 0.512, 0.047)
            label(self.header, view.dates, 0, 0.452, 0.039)
            counts = f'Golf: {view.golf}     Racing: {view.races}     Total: {view.golf + view.races} activities'
            label(self.header, counts, 0, 0.378, 0.052)
            label(self.header, view.milestoneText, -0.78, 0.270, 0.046, text_align=TextNode.ALeft)
            label(self.header, view.windowText, 0.78, 0.270, 0.046, text_align=TextNode.ARight)
            if view.tiers:
                total = view.golf + view.races
                nextGoal = next((t.goal for t in view.tiers if total < t.goal), view.tiers[-1].goal)
                ratio = min(1.0, total / max(1, nextGoal))
                allReached = total >= view.tiers[-1].goal
                DirectWaitBar(
                    parent=self.header, relief=DGG.SUNKEN, borderWidth=(0.008, 0.008),
                    frameSize=(-0.21, 0.21, -0.028, 0.028), pos=(0.04, 0, 0.285),
                    frameColor=BAR_FRAME_COLOR,
                    barColor=BAR_COMPLETE_COLOR if allReached else BAR_FILL_COLOR,
                    range=1.0, value=ratio,
                )
        self.showRewards()

    def selectTier(self, tierId):
        self.selected = tierId
        self.showRewards()

    def sendClaimRequest(self, tierId):
        self.claimPending = True
        if self.claimButton is not None:
            self.claimButton['state'] = DGG.DISABLED
        self.requestClaim(self.view.eventId, tierId)

    def showRewards(self):
        self.closePreview()
        self._clearTilePreviews()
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
            tab = self._makeTierTab(
                self.content, f'Tier {index + 1}  /  {tier.goal}',
                (index - (len(tiers) - 1) / 2) * 0.54, 0.145,
                self.selectTier, extraArgs=[tier.tierId],
            )
            if tier is selected:
                tab['state'] = DGG.DISABLED
        self.showTier(selected, tiers.index(selected) + 1)

    def _makeFallbackImage(self, parent, image, pos, scale):
        tex = loader.loadTexture(IMAGES + image + '.png', okMissing=True)
        if tex is not None:
            DirectLabel(
                parent=parent, relief=None, pos=pos,
                image=tex, image_scale=(scale, 1, scale),
            )
            return
        DirectLabel(
            parent=parent, relief=None, pos=(pos[0], 0, pos[2] - scale * 0.25),
            text='?', text_scale=scale * 1.1, text_fg=INK,
        )

    def showTier(self, tier, number):
        top = 0.015
        label(self.content, f'Tier {number}  /  {tier.goal} activities  /  {tier.state}',
              -0.76, top - 0.015, 0.049, text_align=TextNode.ALeft, text_fg=STATES.get(tier.state, INK))
        self.claimButton = self._makeQuitButton(
            self.content, 'Claim Rewards', 0.535, top, 1.08,
            self.sendClaimRequest, extraArgs=[tier.tierId],
        )
        if self.claimPending or not tier.canClaim or self.requestClaim is None:
            self.claimButton['state'] = DGG.DISABLED

        hasCardArt = all(img is not None for img in self._cardImages)
        stageImg = self._thumbStageImage
        paused = self.isHidden()

        for index, (name, image, status) in enumerate(tier.items):
            x = (index % 2 - 0.5) * 0.765
            z = -0.175 - (index // 2) * 0.235
            tile = DirectButton(
                parent=self.content, pos=(x, 0, z),
                relief=None if hasCardArt else DGG.FLAT, pressEffect=0,
                frameSize=(-0.366, 0.366, -0.10, 0.10),
                image=self._cardImages if hasCardArt else None,
                image_scale=1.0,
                image0_color=CARD_IDLE_COLOR,
                image1_color=CARD_DOWN_COLOR,
                image2_color=CARD_ROLL_COLOR,
                frameColor=CARD_IDLE_COLOR,
                text=name, text_pos=(-0.145, 0.032),
                text_align=TextNode.ALeft, text_wordwrap=9.5, text_scale=0.048, text_fg=INK,
                command=self.openPreview, extraArgs=[name, image],
            )
            thumbStage = DirectFrame(
                parent=tile, relief=None if stageImg is not None else DGG.FLAT,
                pos=(-0.255, 0, 0),
                frameSize=None if stageImg is not None else (-0.085, 0.085, -0.085, 0.085),
                frameColor=STAGE_COLOR,
                image=stageImg, image_scale=1.0, image_color=STAGE_COLOR,
            )
            if stageImg is not None:
                DirectFrame(
                    parent=thumbStage, relief=DGG.FLAT,
                    frameSize=(-0.070, 0.070, -0.070, 0.070),
                    frameColor=STAGE_COLOR,
                )
            preview3d = RewardPreview3D.create(tile, image, (-0.255, 0), boxWidth=0.145, boxHeight=0.145, spin=False)
            if preview3d is not None:
                if paused:
                    preview3d.setPaused(True)
                self.tilePreviews.append(preview3d)
            else:
                self._makeFallbackImage(tile, image, (-0.255, 0, 0), 0.082)
            label(tile, status, -0.145, -0.068, 0.035, text_align=TextNode.ALeft,
                  text_fg=STATES.get(status, INK))

    def openPreview(self, name, image):
        self.closePreview()
        self.header.hide()
        self.content.hide()
        for preview in self.tilePreviews:
            preview.setPaused(True)

        dialogGeom = DGG.getDefaultDialogGeom()
        self.preview = DirectFrame(
            parent=self,
            relief=None if dialogGeom is not None else DGG.RAISED,
            image=dialogGeom,
            image_color=ToontownGlobals.GlobalDialogColor,
            image_scale=(1.32, 1, 1.12),
            image_pos=(0.025, 0, 0.04),
            frameSize=None if dialogGeom is not None else (-0.75, 0.75, -0.64, 0.64),
            frameColor=ToontownGlobals.GlobalDialogColor,
            sortOrder=2,
        )
        label(self.preview, name, 0, 0.50, 0.068, text_wordwrap=20)
        stageImg = self._modalStageImage
        modalStage = DirectFrame(
            parent=self.preview, relief=None if stageImg is not None else DGG.FLAT,
            pos=(0, 0, 0.03),
            frameSize=None if stageImg is not None else (-0.45, 0.45, -0.33, 0.33),
            frameColor=STAGE_COLOR,
            image=stageImg, image_scale=1.0, image_color=STAGE_COLOR,
        )
        if stageImg is not None:
            DirectFrame(
                parent=modalStage, relief=DGG.FLAT,
                frameSize=(-0.428, 0.428, -0.308, 0.308),
                frameColor=STAGE_COLOR,
            )
        self.previewModel = RewardPreview3D.create(
            self.preview, image, (0, 0.03), boxWidth=0.70, boxHeight=0.58, spin=True,
        )
        if self.previewModel is None:
            self._makeFallbackImage(self.preview, image, (0, 0, 0.03), 0.36)
        elif self.isHidden():
            self.previewModel.setPaused(True)
        self._makeQuitButton(self.preview, 'Close', 0, -0.435, 0.95, self.closePreview)

    def closePreview(self):
        if self.previewModel is not None:
            self.previewModel.destroy()
            self.previewModel = None
        if self.preview is not None:
            self.preview.destroy()
            self.preview = None
            if self.header is not None:
                self.header.show()
            if self.content is not None:
                self.content.show()
            if not self.isHidden():
                for preview in self.tilePreviews:
                    preview.setPaused(False)

    def show(self):
        DirectFrame.show(self)
        if self.preview is not None:
            if self.previewModel is not None:
                self.previewModel.setPaused(False)
        else:
            for preview in self.tilePreviews:
                preview.setPaused(False)

    def hide(self):
        if self.previewModel is not None:
            self.previewModel.setPaused(True)
        for preview in self.tilePreviews:
            preview.setPaused(True)
        DirectFrame.hide(self)

    def destroy(self):
        if getattr(self, '_destroyed', False):
            return
        self._destroyed = True
        if self.previewModel is not None:
            self.previewModel.destroy()
            self.previewModel = None
        if self.preview is not None:
            self.preview.destroy()
            self.preview = None
        self._clearTilePreviews()
        self._unloadGuiModels()
        DirectFrame.destroy(self)
