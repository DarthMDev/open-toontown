from direct.directnotify import DirectNotifyGlobal
from toontown.estate.DistributedClosetAI import DistributedClosetAI
from toontown.estate import ClosetGlobals
from toontown.toon import ToonDNA
from toontown.toonbase import TTLocalizer

NONE = ToonDNA.NO_ACCESSORY


class DistributedTrunkAI(DistributedClosetAI):
    """The accessories trunk: like the closet, but for hats, glasses, backpacks and shoes. The trunk shows what the toon wears plus the
    toon's list for each kind; choosing one from the list swaps it with the one worn (so the old one goes back in the trunk)."""
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedTrunkAI')

    # which (ToonDNA bit) -> (get the worn one, wear one, get the list, set the list)
    KINDS = {ToonDNA.HAT: ('getHat', 'b_setHat', 'getHatList', 'b_setHatList'),
             ToonDNA.GLASSES: ('getGlasses', 'b_setGlasses', 'getGlassesList', 'b_setGlassesList'),
             ToonDNA.BACKPACK: ('getBackpack', 'b_setBackpack', 'getBackpackList', 'b_setBackpackList'),
             ToonDNA.SHOES: ('getShoes', 'b_setShoes', 'getShoesList', 'b_setShoesList')}
    ORDER = (ToonDNA.HAT, ToonDNA.GLASSES, ToonDNA.BACKPACK, ToonDNA.SHOES)

    def __init__(self, air, furnitureMgr, catalogItem):
        DistributedClosetAI.__init__(self, air, furnitureMgr, catalogItem)
        self.previewSlots = 0
        self.pendingHatEarPreview = None

    def _state(self, mode, av):
        lists = [list(getattr(av, self.KINDS[k][2])()) if av else [] for k in self.ORDER]
        gender = av.dna.gender if av else 'm'
        self.sendUpdate('setState', [mode, self.customerId, self.getOwnerId(), gender] + lists)

    def _finish(self):
        taskMgr.remove(self.uniqueName('timeout'))
        if self.customerId:
            av = self.air.doId2do.get(self.customerId)
            if av:
                # Local and observer previews both use the rendered Toon. Resend
                # the saved values, including any selection that could not fit.
                for kind, (getWorn, wear, _, _) in self.KINDS.items():
                    if self.previewSlots & kind:
                        getattr(av, 'd_' + wear[2:])(*getattr(av, getWorn)())
            self.ignore(self.air.getAvatarExitEvent(self.customerId))
        self.previewSlots = 0
        self.pendingHatEarPreview = None
        self.customerId = 0
        self.sendUpdate('setState', [ClosetGlobals.CLOSED, 0, self.getOwnerId(), 'm', [], [], [], []])

    def setDNA(self, *args):
        """hat, glasses, backpack, shoes (3 numbers each), finished (0 preview, 1 cancel, 2 done), which (ToonDNA bits)."""
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None or avId != self.customerId or len(args) != 14:
            return
        chosen = {k: tuple(args[i * 3:i * 3 + 3]) for i, k in enumerate(self.ORDER)}
        finished, which = args[12], args[13]
        if finished in (0, 2):
            for kind, item in chosen.items():
                if which & kind and ToonDNA.isUnofferedHolidayAccessory(kind, item[0]):
                    if not (ToonDNA.isValidAccessory(*item, kind) and av.isValidAccessorySetting(kind, *item)):
                        return
        if finished == 0:                         # live preview for everyone watching
            self.previewSlots |= which
            self.sendUpdate('setCustomerDNA', [avId] + list(args[:12]) + [which])
            return
        if finished == 2 and avId == self.getOwnerId():
            # Equipping from storage can free a slot for an unequip in the same checkout.
            for kind in self.ORDER:
                if which & kind and chosen[kind] != NONE:
                    self.__wear(av, kind, chosen[kind])
            full = False
            for kind in self.ORDER:
                if which & kind and chosen[kind] == NONE and not self.__wear(av, kind, NONE):
                    full = True
            if full:
                av.d_setSystemMessage(0, TTLocalizer.TrunkUnequipFull)
            pending = self.pendingHatEarPreview
            if which & ToonDNA.HAT and pending and pending[:3] == chosen[ToonDNA.HAT] == av.getHat():
                av.updateHatEarOverride(pending[:3], pending[3])
        self.d_setMovie(ClosetGlobals.CLOSET_MOVIE_COMPLETE, avId)
        self._finish()
        self.d_setMovie(ClosetGlobals.CLOSET_MOVIE_CLEAR, 0)

    def __wear(self, av, kind, want):
        getWorn, wear, getList, setList = self.KINDS[kind]
        cur = tuple(getattr(av, getWorn)())
        if want == cur:
            return True
        raw = getattr(av, getList)()
        items = [tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)]
        items = [item for item in items if item != NONE]
        if want == NONE:
            if av.isTrunkFull():
                return False
            items.append(cur)
        elif want in items:
            index = items.index(want)
            items[index:index + 1] = [] if cur == NONE else [cur]
        else:
            self.notify.warning('%s chose an accessory they do not own: %s %s' % (av.doId, kind, want))
            return False
        getattr(av, setList)([value for item in items for value in item])
        getattr(av, wear)(*want)
        return True

    def setHatEarPreview(self, model, texture, color, mode):
        avId = self.air.getAvatarIdFromSender()
        if not avId or avId != self.customerId or avId != self.getOwnerId():
            return
        self.pendingHatEarPreview = None
        av = self.air.doId2do.get(avId)
        if (av and model and mode in (ToonDNA.HAT_EARS_DEFAULT, ToonDNA.HAT_EARS_SHOW, ToonDNA.HAT_EARS_HIDE)
                and ToonDNA.isValidAccessory(model, texture, color, ToonDNA.HAT)
                and av.hasAccessory(ToonDNA.HAT, model, texture, color)):
            self.pendingHatEarPreview = (model, texture, color, mode)

    def removeItem(self, idx, texture, color, which):
        item = (idx, texture, color)
        if item == NONE:
            return
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None or avId != self.customerId or avId != self.getOwnerId() or which not in self.KINDS:
            return
        getWorn, wear, getList, setList = self.KINDS[which]
        items = list(getattr(av, getList)())
        for i in range(0, len(items), 3):
            if tuple(items[i:i + 3]) == item:
                del items[i:i + 3]
                getattr(av, setList)(items)
                break
        else:
            if tuple(getattr(av, getWorn)()) == item:
                getattr(av, wear)(*NONE)            # threw away the one being worn
        if which == ToonDNA.HAT and not av.hasAccessory(ToonDNA.HAT, *item):
            av.updateHatEarOverride(item, ToonDNA.HAT_EARS_DEFAULT)
        self._state(ClosetGlobals.OPEN, av)
