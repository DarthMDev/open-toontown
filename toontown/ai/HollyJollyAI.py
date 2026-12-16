"""Server-owned schedule, activity counts and per-item delivery."""

from datetime import datetime, timezone
import time

from direct.directnotify.DirectNotifyGlobal import directNotify
from toontown.ai.HollyJollyGlobals import CARDS, TIERS, ItemState, Window
from toontown.toon import ToonDNA
from toontown.toonbase import GameConfig


notify = directNotify.newCategory('HollyJollyAI')


def parseSchedule(config):
    """Require a complete, explicit UTC schedule; no date is enabled by default."""
    if not isinstance(config, dict) or config.get('enabled') is not True:
        return None
    try:
        eventId = config['id']
        dates = tuple(int(datetime.strptime(config[key], '%Y-%m-%dT%H:%M:%SZ')
                          .replace(tzinfo=timezone.utc).timestamp())
                      for key in ('starts', 'earning_ends', 'claims_end'))
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None
    if type(eventId) is not int or not 0 < eventId <= 0xffffffff:
        return None
    start, end, deadline = dates
    if not 0 <= start < end < deadline <= 0xffffffff:
        return None
    return eventId, start, end, deadline


def schedule():
    return parseSchedule(GameConfig.get('holly_jolly_games', None))


def activeIntroduction(config, now):
    if config and config[1] <= now < config[2]:
        return config[0], config[2]
    return 0, 0


def pendingIntroduction(toon, now):
    """The introduction an already-online toon should be offered right now, as (event, earning end), or (0, 0).

    A toon who was in the game before the event began has no introduction recorded for it, so the server offers it
    when the event starts instead of waiting for the next login. Nothing is offered until the toon has finished the
    tutorial, and never twice for the same event.
    """
    event, cutoff = activeIntroduction(schedule(), now)
    if (not event or event == getattr(toon, 'holidayIntroAtArrival', 0) or not toon.getTutorialAck()
            or event in toon.holidayIntroAcknowledgements):
        return 0, 0
    return event, cutoff


def window(now, start, end, deadline):
    if now < start:
        return Window.UPCOMING
    if now < end:
        return Window.EARNING
    if now < deadline:
        return Window.CLAIMING
    return Window.CLOSED


def getProgress(toon, eventId):
    return toon.holidayEventProgress.get(eventId, (0, 0, (), ()))


def recordCompletion(toon, activity, completedAt):
    """Called only by the accepted activity finish paths, never by a DC request."""
    config = schedule()
    if not config or not config[1] <= completedAt < config[2]:
        return
    eventId = config[0]
    try:
        golf, races, pending, delivered = getProgress(toon, eventId)
        if activity == 'golf':
            golf += 1
        elif activity == 'race':
            races += 1
        else:
            return
        toon.saveHolidayEventProgress(eventId, golf, races, pending, delivered)
        toon.air.writeServerEvent('hollyJollyCompletion', toon.doId, f'{eventId}|{activity}|{golf}|{races}')
        if toon.holidayEventViewRequested:
            sendView(toon)
    except Exception as error:
        notify.warning(f'Event completion failed for Toon {toon.doId}: {error}')


def deliveryUnits(toon, cardId):
    """A top, shorts, and compatible skirt have distinct, immutable delivery IDs."""
    _, _, kind, item = CARDS[cardId]
    base = cardId * 4
    if kind != 'outfit':
        value = item if kind == 'costume' else (getattr(ToonDNA, item), 0, 0)
        return [(base, kind, value)]
    tint = 27
    top = (getattr(ToonDNA, item + '_SHIRT'), tint, getattr(ToonDNA, item + '_SLEEVES'), tint)
    male = toon.getStyle().getGender() == 'm'
    shorts = getattr(ToonDNA, item + ('_BOY_SHORTS' if male else '_GIRL_SHORTS'))
    units = [(base, 'top', top), (base + 1, 'bottom', (shorts, tint))]
    if not male:
        units.append((base + 2, 'bottom', (getattr(ToonDNA, item + '_SKIRT'), tint)))
    return units


def owns(stored, worn, item):
    if item == tuple(worn):
        return True
    step = len(item)
    return any(tuple(stored[index:index + step]) == item for index in range(0, len(stored), step))


def deliver(toon, kind, item):
    if kind == 'costume':
        if toon.holidayDoodleEntitlements & item:
            return ItemState.ALREADY_OWNED
        toon.b_setHolidayDoodleEntitlements(toon.holidayDoodleEntitlements | item)
        return ItemState.DELIVERED
    if kind in ('top', 'bottom'):
        dna = toon.getStyle()
        if kind == 'top':
            get, save, add = toon.getClothesTopsList, toon.b_setClothesTopsList, toon.addToClothesTopsList
            worn = (dna.topTex, dna.topTexColor, dna.sleeveTex, dna.sleeveTexColor)
        else:
            get, save, add = toon.getClothesBottomsList, toon.b_setClothesBottomsList, toon.addToClothesBottomsList
            worn = (dna.botTex, dna.botTexColor)
        if owns(get(), worn, item):
            return ItemState.ALREADY_OWNED
        if toon.isClosetFull():
            return ItemState.CLOSET_FULL
        added = add(*item)
    else:
        if kind == 'hat':
            slot, worn, get, save = ToonDNA.HAT, toon.getHat(), toon.getHatList, toon.b_setHatList
        else:
            slot, worn, get, save = ToonDNA.BACKPACK, toon.getBackpack(), toon.getBackpackList, toon.b_setBackpackList
        if owns(get(), worn, item):
            return ItemState.ALREADY_OWNED
        if not toon.checkAccessorySanity(slot, *item):
            return ItemState.UNAVAILABLE
        if not toon.getMaxAccessories():
            return ItemState.NO_TRUNK
        if toon.isTrunkFull():
            return ItemState.TRUNK_FULL
        added = toon.addToAccessoriesList(slot, *item)
    if not added:
        return ItemState.UNAVAILABLE
    save(get())
    return ItemState.DELIVERED


def sendView(toon):
    config = schedule()
    if not config:
        toon.sendUpdate('setHolidayEventView', [0, 0, 0, 0, 0, 0, 0, []])
        return
    eventId, start, end, deadline = config
    state = window(time.time(), start, end, deadline)
    golf, races, pending, delivered = getProgress(toon, eventId)
    tiers = []
    for tierId, threshold, cardIds in TIERS:
        eligible = golf + races >= threshold and state != Window.UPCOMING
        units = []
        for cardId in cardIds:
            for unitId, _, _ in deliveryUnits(toon, cardId):
                status = ItemState.LOCKED
                if unitId in delivered:
                    status = ItemState.DELIVERED
                elif unitId in pending:
                    status = ItemState.PENDING
                elif eligible:
                    status = ItemState.AVAILABLE
                units.append((unitId, cardId, status))
        statuses = {row[2] for row in units}
        canClaim = eligible and state in (Window.EARNING, Window.CLAIMING) and statuses != {ItemState.DELIVERED}
        tiers.append((tierId, threshold, canClaim, units))
    toon.sendUpdate('setHolidayEventView', [eventId, state, start, end, deadline, golf, races, tiers])


def claim(toon, eventId, tierId, requestId):
    config = schedule()
    tier = next((spec for spec in TIERS if spec[0] == tierId), None)
    golf, races, pending, delivered = getProgress(toon, eventId)
    outcomes = []
    if (config and config[0] == eventId and tier and golf + races >= tier[1]
            and window(time.time(), *config[1:]) in (Window.EARNING, Window.CLAIMING)):
        delivered = set(delivered)
        pending = set(pending)
        units = [(cardId, unit) for cardId in tier[2] for unit in deliveryUnits(toon, cardId)]
        pending.update(unitId for _, (unitId, _, _) in units if unitId not in delivered)
        toon.saveHolidayEventProgress(eventId, golf, races, pending, delivered)
        for cardId, (unitId, kind, item) in units:
            if unitId in delivered:
                status = ItemState.ALREADY_OWNED
            else:
                try:
                    status = deliver(toon, kind, item)
                except Exception as error:
                    notify.warning(f'Event item {unitId} could not be delivered to Toon {toon.doId}: {error}')
                    status = ItemState.UNAVAILABLE
                if status in (ItemState.DELIVERED, ItemState.ALREADY_OWNED):
                    delivered.add(unitId)
                    pending.discard(unitId)
                    toon.saveHolidayEventProgress(eventId, golf, races, pending, delivered)
            outcomes.append((unitId, cardId, status))
        toon.air.writeServerEvent('hollyJollyClaim', toon.doId, f'{eventId}|{tierId}|{outcomes}')
    toon.sendUpdate('setHolidayClaimResult', [eventId, tierId, requestId, outcomes])
    sendView(toon)
