"""Makeover: a toon that already exists goes back through Make-a-Toon (species, body, colours, clothes, and a new name if the player wants
one), for jellybeans. The price is gameconfig.json "makeover_beans" (default 1000), taken from the toon's jar first, then the bank.

The new look must be one Make-a-Toon could make, except that the toon may keep the clothes and colours it already had."""
from toontown.toon import ToonDNA
from toontown.toonbase import GameConfig

DEFAULT_COST = 1000

# answers from the server (AstronLoginManager.makeoverResponse)
OK = 0
NOT_ENOUGH_BEANS = 1
NOT_ALLOWED = 2
FAILED = 3


def cost():
    return int(GameConfig.get('makeover_beans', DEFAULT_COST))


def canAfford(av):
    """The jar and the bank together cover the price (the server checks again when the makeover is saved)."""
    try:
        return av.getTotalMoney() >= cost()
    except Exception:
        return False


def leaveForMakeover():
    """From the clothing shop: teleport out of the world to Pick-a-Toon, which starts the makeover for this toon right away and brings
    it back into the game when it is done (ToontownClientRepository.enterChooseAvatar)."""
    from toontown.toonbase import ToontownGlobals
    base.cr.pendingMakeover = base.localAvatar.doId
    place = base.cr.playGame.getPlace()
    if place:
        try:
            place.fsm.request('stopped')
        except Exception:
            pass
    base.localAvatar.collisionsOff()

    def go(*args):
        if base.cr.timeManager:
            base.cr.timeManager.setDisconnectReason(ToontownGlobals.DisconnectBookExit)
        base.transitions.fadeScreen(1.0)
        base.cr.gameFSM.request('closeShard')

    base.localAvatar.b_setAnimState('TeleportOut', 1, go, [0])


def preserveClothes(oldNet, newNet, tops, bottoms):
    """Put replaced clothes in the closet; holiday bottoms follow a gender change."""
    old = ToonDNA.ToonDNA(oldNet)
    new = ToonDNA.ToonDNA(newNet)
    tops, bottoms = list(tops), list(bottoms)

    def remember(items, item):
        step = len(item)
        if not any(tuple(items[i:i + step]) == item for i in range(0, len(items), step)):
            items.extend(item)

    oldTop = (old.topTex, old.topTexColor, old.sleeveTex, old.sleeveTexColor)
    newTop = (new.topTex, new.topTexColor, new.sleeveTex, new.sleeveTexColor)
    if oldTop != newTop:
        remember(tops, oldTop)

    oldBottom = (old.botTex, old.botTexColor)
    if old.gender != new.gender:
        # The two genders use different texture indices. Convert owned holiday
        # bottoms, including skirts, to the other gender's holiday shorts.
        holidayBottoms = {}
        for outfit in ('MERRY_BRIGHT', 'SANTA', 'SNOWMAN', 'SNOWFLAKE'):
            boy = getattr(ToonDNA, outfit + '_BOY_SHORTS')
            girl = getattr(ToonDNA, outfit + '_GIRL_SHORTS')
            skirt = getattr(ToonDNA, outfit + '_SKIRT')
            holidayBottoms.update({boy: girl} if old.gender == 'm' else {girl: boy, skirt: boy})
        converted = []
        for i in range(0, len(bottoms), 2):
            remember(converted, (holidayBottoms.get(bottoms[i], bottoms[i]), bottoms[i + 1]))
        bottoms = converted
        if old.botTex in holidayBottoms:
            oldBottom = (holidayBottoms[old.botTex], old.botTexColor)
        else:
            oldBottom = None
    if oldBottom and oldBottom != (new.botTex, new.botTexColor):
        remember(bottoms, oldBottom)
    # Preserve ownership even if the closet is full. Normal purchases still
    # enforce its limit; a makeover must never discard an already owned outfit.
    return tops, bottoms


def problem(oldNet, newNet):
    """Why the look in newNet can't replace oldNet, or '' when it can."""
    new = ToonDNA.ToonDNA()
    if not new.isValidNetString(newNet):
        return 'invalid dna'
    new.makeFromNetString(newNet)
    old = ToonDNA.ToonDNA()
    old.makeFromNetString(oldNet)
    gender = new.getGender()
    sameGender = gender == old.getGender()

    colours = ToonDNA.defaultBoyColorList if gender == 'm' else ToonDNA.defaultGirlColorList
    for part in ('headColor', 'armColor', 'legColor'):
        value = getattr(new, part)
        if value not in colours and value != getattr(old, part):
            return 'colour ' + part

    top = (new.topTex, new.topTexColor, new.sleeveTex, new.sleeveTexColor)
    oldTop = (old.topTex, old.topTexColor, old.sleeveTex, old.sleeveTexColor)
    if top not in ToonDNA.getTops(gender) and not (sameGender and top == oldTop):
        return 'top'
    bottom = (new.botTex, new.botTexColor)
    if bottom not in ToonDNA.getBottoms(gender) and not (sameGender and bottom == (old.botTex, old.botTexColor)):
        return 'bottom'

    # the torso's second letter says shorts ('s') or skirt ('d'), and has to match the bottoms
    if gender == 'm':
        wantStyle = 's'
    else:
        wantStyle = 'd' if ToonDNA.GirlBottoms[new.botTex][1] == ToonDNA.SKIRT else 's'
    if len(new.torso) != 2 or new.torso[1] != wantStyle:
        return 'torso'
    return ''
