"""Private world-space conversation with ordinary Shticker Book navigation."""

from direct.directnotify.DirectNotifyGlobal import directNotify
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectLabel
from direct.interval.IntervalGlobal import ActorInterval, Func, Sequence
from direct.showbase.DirectObject import DirectObject
from panda3d.core import Plane, PlaneNode, Point3, TextNode, Vec3
from panda3d.otp import CFSpeech
from otp.avatar.Avatar import Avatar
from otp.otpbase import OTPGlobals
from toontown.hood import ZoneUtil
from toontown.quest.BlinkingArrows import BlinkingArrows
from toontown.toon.ChristmasFlippyPlacement import clearView, findPlacement, fitsView
from toontown.toonbase import TTLocalizer


class ChristmasIntroduction(DirectObject):
    notify = directNotify.newCategory('ChristmasIntroduction')
    OPEN_BOOK, EVENTS, HOLIDAY, CLOSE_BOOK, FAREWELL, DEPARTURE = range(2, 8)
    MAX_PRESENTATION_SECONDS = 180

    def __init__(self, avatar):
        self.avatar = avatar
        self.taskName = avatar.uniqueName('christmas-introduction')
        self.requested = self.pending = False
        self.eventId = 0
        self.frame = self.actor = self.track = self.gesture = self.place = None
        self.arrows = None
        self.locked = False
        self.accept('holidayIntroWalkReady', self.walkReady)
        self.accept('stickerBookAsleep', self.onStickerBookAsleep)

    def onStickerBookAsleep(self):
        if self.actor is not None or self.locked:
            self.cleanup()

    @staticmethod
    def supportsPlace(place):
        from toontown.building.ToonInterior import ToonInterior
        from toontown.estate.Estate import Estate
        from toontown.estate.House import House
        from toontown.safezone.Playground import Playground
        from toontown.town.Street import Street

        return isinstance(place, (Playground, Street, Estate, House, ToonInterior))

    def walkReady(self, place):
        if self.actor is not None:
            # Returning from the Book re-enters stock Walk. This event is
            # synchronous, so movement stays disabled before the next frame.
            if getattr(self.avatar, 'sleepFlag', 0):
                self.cleanup()
            elif self.locked and place is self.place and self.samePlace():
                self.avatar.disableAvatarControls()
            return
        if (self.pending or (self.requested and not self.eventId)
                or not self.avatar.tutorialAck or not self.supportsPlace(place)):
            return
        if self.eventId and (self.avatar.defaultShard != self.shard or globalClock.getRealTime() >= self.cutoff):
            self.cleanup()
            return
        self.place = place
        taskMgr.remove(self.taskName)
        self.waitUntil = globalClock.getRealTime() + 45
        taskMgr.doMethodLater(.6, self.findArrival, self.taskName)

    def currentPlace(self):
        playGame = getattr(base.cr, 'playGame', None)
        return playGame.getPlace() if playGame is not None else None

    def safe(self, starting=False):
        if (self.place is None or self.currentPlace() is not self.place or ZoneUtil.tutorialDict
                or self.avatar.ghostMode or self.avatar.isDisguised or self.avatar.hp <= 0
                or getattr(self.avatar, 'battleId', 0) > 0
                or getattr(self.avatar, 'sleepFlag', 0)):
            return False
        fsm = getattr(self.place, 'fsm', None)
        state = fsm.getCurrentState() if fsm is not None else None
        if state is None:
            return False
        book = self.avatar.book
        if state.getName() == 'stickerBook':
            return not starting and not book.safeMode
        if state.getName() != 'walk':
            return False
        walk = self.place.walkStateData.fsm.getCurrentState()
        return (walk is not None and walk.getName() == 'walking'
                and (not starting or (not render.isHidden()
                                      and self.avatar.avatarControlsEnabled
                                      and not getattr(self.avatar.controlManager.currentControls, 'isAirborne', False)
                                      and not getattr(self.avatar, 'guiConflict', False)
                                      and not book.bookOpenButton.isHidden())))

    def findArrival(self, task):
        now = globalClock.getRealTime()
        if self.currentPlace() is not self.place or now >= self.waitUntil:
            return task.done
        if not self.safe(starting=True) or getattr(self.avatar, 'eventsPage', None) is None:
            return task.again
        if not self.requested:
            self.requested = self.pending = True
            self.shard = self.avatar.defaultShard
            self.requestSentAt = now
            self.avatar.sendUpdate('requestHolidayIntro', [])
            taskMgr.doMethodLater(10, self.offerTimedOut, self.taskName)
            return task.done
        if now >= self.cutoff:
            self.cleanup()
            return task.done
        position = self.avatar.getPos(render)
        hasWater, water = ZoneUtil.getWakeInfo(zoneId=self.place.getZoneId())
        occupied = [other.getPos(render) for other in Avatar.ActiveAvatars
                    if other is not self.avatar and not other.isEmpty() and render.isAncestorOf(other)
                    and not other.isHidden()]
        point = findPlacement(render, base.cam, base.camLens, position,
                              self.avatar.getQuat(render).getForward(), water if hasWater else None, occupied)
        if point is None:
            task.delayTime = 2
            return task.again
        self.zone = self.place.getZoneId()
        self.endsAt = min(self.cutoff, now + self.MAX_PRESENTATION_SECONDS)
        try:
            self.createPresentation(point, position)
        except Exception as error:
            self.notify.warning(f'Could not open the holiday introduction: {error}')
            self.cleanup()
            return task.done
        taskMgr.doMethodLater(.15, self.update, self.taskName)
        return task.done

    def offerTimedOut(self, task):
        self.cleanup()
        return task.done

    def receiveOffer(self, eventId, earningEnd, serverTime):
        if not self.pending:
            self.receivePushedOffer(eventId, earningEnd, serverTime)
            return
        self.pending = False
        taskMgr.remove(self.taskName)
        self.cutoff = self.requestSentAt + earningEnd - serverTime
        if not eventId or self.cutoff <= globalClock.getRealTime() or self.avatar.defaultShard != self.shard:
            self.cleanup()
            return
        self.eventId = eventId
        if self.currentPlace() is self.place:
            self.walkReady(self.place)

    def receivePushedOffer(self, eventId, earningEnd, serverTime):
        """The server starts the event while this toon is already playing, so it sends the offer unasked."""
        now = globalClock.getRealTime()
        cutoff = now + earningEnd - serverTime
        if (not eventId or self.eventId or self.actor is not None or not self.avatar.tutorialAck
                or cutoff <= now):
            return
        # An earlier answer of "no event yet" ended the listener and the one-request-per-login rule, so reset both.
        self.accept('holidayIntroWalkReady', self.walkReady)
        self.accept('stickerBookAsleep', self.onStickerBookAsleep)
        self.requested = True
        self.requestSentAt = now
        self.shard = self.avatar.defaultShard
        self.cutoff = cutoff
        self.eventId = eventId
        place = self.currentPlace()
        if place is not None:
            self.walkReady(place)

    def samePlace(self):
        return (self.place is not None and self.currentPlace() is self.place and self.avatar.defaultShard == self.shard
                 and self.place.getZoneId() == self.zone)

    def createPresentation(self, point, position):
        from toontown.toon.ChristmasFlippy import makeFlippy

        self.actor = makeFlippy()
        self.actor.uniqueName = lambda hook: self.avatar.uniqueName('jolly-ranger-' + hook)
        self.actor.reparentTo(render)
        self.actor.setPos(render, point)
        self.actor.lookAt(render, Point3(position.x, position.y, point.z))
        self.actor.setActiveShadow(0)
        self.actor.hideShadow()
        self.actor.pose('teleport', self.actor.getNumFrames('teleport') - 1)
        self.actor.getGeomNode().hide()
        self.actor.nametag3d.hide()
        floor = self.actor.attachNewNode(PlaneNode('flippy-floor', Plane(Vec3(0, 0, 1), Point3(0))))
        self.actor.getGeomNode().setClipPlane(floor)
        self.floor = floor
        self.step = -1
        self.lastSpeech = None
        self.arrowBounds = None
        self.unseenSince = None
        self.arrows = BlinkingArrows(parent=aspect2d)
        self.frame = DirectLabel(parent=aspect2d, relief=None, state=DGG.DISABLED,
                                 image=DGG.getDefaultDialogGeom(), image_scale=(1.54, 1, .145),
                                 image_color=OTPGlobals.GlobalDialogColor, pos=(0, 0, -.855),
                                 text='', text_font=OTPGlobals.getInterfaceFont(), text_scale=.045,
                                 text_wordwrap=32, text_pos=(0, .018), text_fg=(.18, .13, .08, 1))
        self.frame.setBin('gui-popup', 0)
        self.frame.hide()
        self.locked = True
        self.avatar.disableAvatarControls()
        self.track = Sequence(self.actor.getTeleportInTrack(), Func(self.arrived), autoFinish=0)
        self.track.start()

    def arrived(self):
        self.track = None
        self.actor.getGeomNode().clearClipPlane(self.floor)
        self.actor.addActive()
        self.actor.hideNametag2d()
        self.actor.showShadow()
        self.actor.setActiveShadow(1)
        self.step = 0
        # Record the introduction as seen as soon as the Ranger has arrived. Waiting for the goodbye meant that any
        # interruption (walking off, a teleport, logging out) saved nothing and he came back at the next login.
        if self.eventId:
            self.avatar.sendUpdate('acknowledgeHolidayIntro', [self.eventId, 0])
        self.wave()

    def wave(self):
        if self.gesture is not None:
            self.gesture.pause()
        self.gesture = Sequence(ActorInterval(self.actor, 'wave'), Func(self.actor.loop, 'neutral'))
        self.gesture.start()

    def line(self):
        if self.step == self.CLOSE_BOOK:
            return TTLocalizer.ChristmasIntroCloseBook
        if self.step == self.FAREWELL:
            return TTLocalizer.ChristmasIntroLines[-1]
        return TTLocalizer.ChristmasIntroLines[self.step]

    def worldVisible(self):
        return (not render.isHidden() and not self.avatar.book.entered
                and fitsView(render, base.cam, base.camLens, self.actor.getPos(render)))

    def highlight(self, target):
        bounds = None
        if target is not None and not target.isEmpty() and not target.isHidden():
            left, right, bottom, top = target.guiItem.getFrame()
            corners = [self.arrows.parent.getRelativePoint(target, Point3(x, 0, z))
                       for x in (left, right) for z in (bottom, top)]
            bounds = (min(p.x for p in corners), max(p.x for p in corners),
                      min(p.z for p in corners), max(p.z for p in corners))
        if bounds == self.arrowBounds:
            return
        self.arrowBounds = bounds
        if bounds is None:
            self.arrows.arrowsOff()
            return
        left, right, bottom, top = bounds
        scale = .10
        # The stock arrow points along +X; its tip is half a model unit
        # from its origin. Leave a small gap beyond the target's edge.
        offset = scale / 2 + .014
        if top > .80 or bottom < -.72:
            x1 = left + (right - left) * .28
            x2 = right - (right - left) * .28
            z, roll = (bottom - offset, -90) if top > .80 else (top + offset, 90)
            self.arrows.arrowsOn(x1, z, roll, x2, z, roll)
        else:
            # Side-by-side with the tab, not over the row above it.
            mid = (bottom + top) / 2
            self.arrows.arrowsOn(left - offset, mid, 0, right + offset, mid, 180)
        self.arrows.arrow1.setScale(scale)
        self.arrows.arrow2.setScale(scale)

    def refreshDialogue(self, book, events, visible):
        step = self.step
        event = self.actor.uniqueName('doneChatPage')
        if book.entered:
            if self.lastSpeech is not None:
                self.ignore(event)
                self.actor.clearChat()
                self.lastSpeech = None
            target, message = {
                self.EVENTS: (book.getPageTab(events), TTLocalizer.ChristmasIntroLines[self.EVENTS]),
                self.HOLIDAY: (events.holidayTab, TTLocalizer.ChristmasIntroLines[self.HOLIDAY]),
            }.get(step, (book.bookCloseButton, TTLocalizer.ChristmasIntroCloseBook if step == self.CLOSE_BOOK
                         else TTLocalizer.TutorialBook3))
            if self.frame['text'] != message:
                self.frame['text'] = message
            self.frame.show()
            self.highlight(target)
        else:
            self.frame.hide()
            self.highlight(book.bookOpenButton if step == self.OPEN_BOOK else None)
            if not visible or self.lastSpeech == step:
                return
            self.lastSpeech = step
            if step == self.OPEN_BOOK:
                self.actor.clearChat()
                self.actor.setChatAbsolute(self.line(), CFSpeech)
            elif step in (0, 1, self.FAREWELL):
                self.acceptOnce(event, self.continueIntro)
                self.actor.setLocalPageChat(self.line(), 0)

    def continueIntro(self, elapsed):
        if not self.samePlace() or not self.safe() or self.avatar.book.entered:
            return
        if self.step == self.FAREWELL:
            self.beginDeparture()
        elif self.step in (0, 1):
            self.step += 1

    def update(self, task):
        try:
            return self.updatePresentation(task)
        except Exception as error:
            self.notify.warning(f'Holiday introduction ended: {error}')
            self.cleanup()
            return task.done

    def updatePresentation(self, task):
        if (globalClock.getRealTime() >= self.endsAt or not self.samePlace() or not self.safe()
                or self.actor.getDistance(self.avatar) > 13):
            self.cleanup()
            return task.done
        if self.step == self.DEPARTURE and (self.avatar.book.entered or render.isHidden()):
            self.cleanup()
            return task.done
        if self.track is not None:
            if not self.track.isPlaying():
                self.cleanup()
                return task.done
            return task.again
        from toontown.shtiker.EventsPage import EventsPage_Holiday

        book, events = self.avatar.book, self.avatar.eventsPage
        visible = self.worldVisible() and clearView(render, base.cam, self.actor.getPos(render))
        if self.OPEN_BOOK <= self.step <= self.CLOSE_BOOK:
            if book.entered and self.step != self.CLOSE_BOOK:
                if not book.isOnPage(events):
                    self.step = self.EVENTS
                elif events.getMode() != EventsPage_Holiday:
                    self.step = self.HOLIDAY
                else:
                    self.step = self.CLOSE_BOOK
            elif not book.entered and self.step in (self.EVENTS, self.HOLIDAY):
                self.step = self.OPEN_BOOK
            elif self.step == self.CLOSE_BOOK and visible and self.walking():
                self.step = self.FAREWELL
                self.wave()
        if not book.entered and not visible and self.step in (0, 1, self.CLOSE_BOOK, self.FAREWELL):
            now = globalClock.getRealTime()
            if self.unseenSince is None:
                self.unseenSince = now
            elif now - self.unseenSince >= 10:
                self.cleanup()
                return task.done
        else:
            self.unseenSince = None
        self.refreshDialogue(book, events, visible)
        return task.again

    def beginDeparture(self):
        if globalClock.getRealTime() >= self.endsAt or not self.worldVisible():
            return
        self.step = self.DEPARTURE
        self.frame.hide()
        self.highlight(None)
        self.actor.clearChat()
        if self.gesture is not None:
            self.gesture.pause()
        self.actor.setActiveShadow(0)
        self.actor.hideShadow()
        self.actor.nametag3d.hide()
        self.actor.getGeomNode().setClipPlane(self.floor)
        self.track = Sequence(self.actor.getTeleportOutTrack(autoFinishTrack=0),
                              Func(self.departed), autoFinish=0)
        self.track.start()
        self.endsAt = min(self.cutoff, globalClock.getRealTime() + 5)

    def departed(self):
        self.track = None
        self.cleanup()

    def walking(self):
        place = self.currentPlace()
        fsm = getattr(place, 'fsm', None)
        state = fsm.getCurrentState() if fsm is not None else None
        return state is not None and state.getName() == 'walk'

    def cleanup(self, restoreMovement=True):
        self.ignoreAll()
        self.pending = False
        taskMgr.remove(self.taskName)
        if self.locked:
            self.locked = False
            if restoreMovement and self.samePlace() and self.walking():
                self.avatar.enableAvatarControls()
        for track in (self.track, self.gesture):
            if track is not None:
                track.pause()
        self.track = self.gesture = None
        if self.actor is not None:
            if self.actor in Avatar.ActiveAvatars:
                self.actor.removeActive()
            self.actor.delete()
            self.actor = None
        if self.frame is not None:
            self.frame.destroy()
            self.frame = None
        if self.arrows is not None:
            self.arrows.delete()
            self.arrows = None
        self.eventId = 0
        self.place = None
