"""Stock gag shop quotes and the local preset format."""

from typing import NamedTuple

from toontown.toonbase import ToontownBattleGlobals as Battle
from toontown.toonbase import ToontownGlobals


OK, INVALID, CHANGED, UNAVAILABLE, ITEM_LIMIT, BAG_FULL, NO_BEANS, SATISFIED, CLOSED = range(9)
RESTOCK, EQUIP = range(2)
SLOT_COUNT = 5
NAME_LIMIT = 20
COUNTS = len(Battle.Tracks) * len(Battle.Levels[0])
SETTINGS_KEY = 'gag-presets-v1'


class Quote(NamedTuple):
    status: int
    additions: bytes
    removals: bytes
    cost: int
    inventory: bytes

    def matches(self, additions, removals, cost):
        return (self.additions, self.removals, self.cost) == (additions, removals, cost)


def loadSlots(settings, toonId):
    saved = settings.getSetting(SETTINGS_KEY)
    records = saved.get(str(toonId)) if isinstance(saved, dict) else None
    slots = [None] * SLOT_COUNT
    if isinstance(records, list):
        for index, record in enumerate(records[:SLOT_COUNT]):
            if not isinstance(record, dict):
                continue
            name, counts = record.get('name'), record.get('counts')
            if (isinstance(name, str) and name.strip() and len(name) <= NAME_LIMIT
                    and name.isprintable() and isinstance(counts, list) and len(counts) == COUNTS
                    and all(type(count) is int and 0 <= count <= 255 for count in counts)):
                slots[index] = {'name': name.strip(), 'counts': counts}
    return slots


def saveSlots(settings, toonId, slots):
    previous = settings.getSetting(SETTINGS_KEY)
    updated = dict(previous) if isinstance(previous, dict) else {}
    updated[str(toonId)] = slots
    settings.updateSetting(SETTINGS_KEY, updated)
    try:
        if settings.writeSettings():
            return True
    except OSError:
        pass
    settings.updateSetting(SETTINGS_KEY, previous)
    return False


def quote(toon, target, mode):
    """Stage the exact inventory and price from the current Toon without mutating it."""
    inventory = toon.inventory
    current = inventory.makeNetString()
    if mode not in (RESTOCK, EQUIP) or len(target) != COUNTS or len(current) != COUNTS:
        return Quote(INVALID, b'', b'', 0, current)

    additions = bytearray()
    removals = bytearray()
    unavailable = False
    exceedsItemLimit = False
    fullAccess = toon.getGameAccess() == ToontownGlobals.AccessFull
    index = 0
    for track, levels in enumerate(Battle.Levels):
        for level in range(len(levels)):
            delta = target[index] - current[index]
            added = max(0, delta)
            removed = max(0, -delta) if mode == EQUIP else 0
            if added or removed:
                if (level > Battle.LAST_REGULAR_GAG_LEVEL or not toon.hasTrackAccess(track)
                        or toon.experience.getExpLevel(track) < level
                        or (not fullAccess and (Battle.gagIsPaidOnly(track, level)
                                                or Battle.gagIsVelvetRoped(track, level)))):
                    unavailable = True
                elif target[index] > inventory.getMax(track, level):
                    exceedsItemLimit = True
            additions.append(added)
            removals.append(removed)
            index += 1

    cost = sum(additions)
    removedCount = sum(removals)
    status = OK
    if unavailable:
        status = UNAVAILABLE
    elif exceedsItemLimit:
        status = ITEM_LIMIT
    elif not cost and not removedCount:
        status = SATISFIED
    elif inventory.totalProps + cost - removedCount > toon.getMaxCarry():
        status = BAG_FULL
    elif cost > toon.getMoney():
        status = NO_BEANS
    result = bytes(held + added - removed for held, added, removed in zip(current, additions, removals))
    return Quote(status, bytes(additions), bytes(removals), cost, result)
