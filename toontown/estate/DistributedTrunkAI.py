from direct.directnotify import DirectNotifyGlobal
from direct.distributed import ClockDelta
from direct.task.Task import Task
from toontown.estate import ClosetGlobals
from toontown.estate import DistributedClosetAI
from toontown.toon import ToonDNA
from toontown.toonbase import TTLocalizer

NONE = ToonDNA.NO_ACCESSORY


class DistributedTrunkAI(DistributedClosetAI.DistributedClosetAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedTrunkAI')

    # [CUSTOM - anywhere]: accessory kind -> (getWorn, b_setWorn, getList, b_setList)
    KINDS = {
        ToonDNA.HAT: ('getHat', 'b_setHat', 'getHatList', 'b_setHatList'),
        ToonDNA.GLASSES: ('getGlasses', 'b_setGlasses', 'getGlassesList', 'b_setGlassesList'),
        ToonDNA.BACKPACK: ('getBackpack', 'b_setBackpack', 'getBackpackList', 'b_setBackpackList'),
        ToonDNA.SHOES: ('getShoes', 'b_setShoes', 'getShoesList', 'b_setShoesList'),
    }
    ORDER = (ToonDNA.HAT, ToonDNA.GLASSES, ToonDNA.BACKPACK, ToonDNA.SHOES)

    def __init__(self, air, furnitureMgr, catalogItem):
        DistributedClosetAI.DistributedClosetAI.__init__(self, air, furnitureMgr, catalogItem)
        self.hatList = []
        self.glassesList = []
        self.backpackList = []
        self.shoesList = []
        self.gender = 'm'
        self.deletedAccessories = []
        self.previewSlots = 0
        self.pendingHatEarPreview = None

    def delete(self):
        self.notify.debug('delete()')
        self.ignoreAll()
        self.customerDNA = None
        self.customerId = None
        self.deletedAccessories = []
        self.pendingHatEarPreview = None
        taskMgr.remove(self.uniqueName('clearMovie'))
        DistributedClosetAI.DistributedClosetAI.delete(self)

    def enterAvatar(self):
        self.notify.debug('enterAvatar')
        avId = self.air.getAvatarIdFromSender()
        if self.busy > 0:
            self.freeAvatar(avId)
            return

        av = self.air.doId2do.get(avId)
        if not av:
            return

        self.customerDNA = (tuple(av.getHat()), tuple(av.getGlasses()), tuple(av.getBackpack()), tuple(av.getShoes()))
        self.customerId = avId
        self.busy = avId
        self.timedOut = 0
        self.previewSlots = 0
        self.pendingHatEarPreview = None
        self.deletedAccessories = []

        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])
        self.acceptOnce('bootAvFromEstate-' + str(avId), self.__handleBootMessage, extraArgs=[avId])

        if self.ownerId:
            self.ownerAv = None
            if self.ownerId in self.air.doId2do:
                self.ownerAv = self.air.doId2do[self.ownerId]
                self.__openTrunk()
            else:
                self.air.dbInterface.queryObject(
                    self.air.dbId, self.ownerId, self.__handleOwnerQuery,
                    self.air.dclassesByName['DistributedToonAI'],
                    fieldNames=('setHatList', 'setGlassesList', 'setBackpackList', 'setShoesList', 'setDNAString'),
                )
        else:
            self.notify.debug("this house has no owner, therefore we can't use the trunk")
            self.completePurchase(avId)

    def __openTrunk(self):
        self.notify.debug('__openTrunk')
        if self.ownerAv is None:
            self.notify.warning('ownerAv is none while trying to open trunk.')
            self.completePurchase(self.customerId)
            return

        self.hatList = list(self.ownerAv.getHatList())
        self.glassesList = list(self.ownerAv.getGlassesList())
        self.backpackList = list(self.ownerAv.getBackpackList())
        self.shoesList = list(self.ownerAv.getShoesList())
        self.gender = self.ownerAv.dna.gender

        self.sendUpdate('setState', [
            ClosetGlobals.OPEN, self.customerId, self.ownerAv.doId, self.gender,
            self.hatList, self.glassesList, self.backpackList, self.shoesList,
        ])
        taskMgr.doMethodLater(ClosetGlobals.TIMEOUT_TIME, self.sendTimeoutMovie, self.uniqueName('clearMovie'))

    def __handleOwnerQuery(self, dclass, fields):
        if not self.customerId:
            return
        if not fields:
            self.completePurchase(self.customerId)
            return

        self.hatList = list(fields.get('setHatList', ([],))[0])
        self.glassesList = list(fields.get('setGlassesList', ([],))[0])
        self.backpackList = list(fields.get('setBackpackList', ([],))[0])
        self.shoesList = list(fields.get('setShoesList', ([],))[0])
        dnaBlob = fields.get('setDNAString', (b'',))[0]
        if dnaBlob:
            style = ToonDNA.ToonDNA()
            style.makeFromNetString(dnaBlob)
            self.gender = style.gender
        else:
            self.gender = 'm'

        self.sendUpdate('setState', [
            ClosetGlobals.OPEN, self.customerId, self.ownerId, self.gender,
            self.hatList, self.glassesList, self.backpackList, self.shoesList,
        ])
        taskMgr.doMethodLater(ClosetGlobals.TIMEOUT_TIME, self.sendTimeoutMovie, self.uniqueName('clearMovie'))

    def removeItem(self, idx, textureIdx, colorIdx, which):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None or avId != self.customerId:
            return
        if self.ownerId != avId:
            self.air.writeServerEvent('suspicious', avId, "Toon tried to delete an accessory that wasn't theirs.")
            return
        if which not in self.KINDS:
            return
        item = (idx, textureIdx, colorIdx)
        if item == NONE:
            return
        self.deletedAccessories.append((which, idx, textureIdx, colorIdx))

    def setHatEarPreview(self, model, texture, color, mode):
        # [CUSTOM - anywhere]: store pending per-hat ear visibility override for checkout
        avId = self.air.getAvatarIdFromSender()
        if not avId or avId != self.customerId or avId != self.ownerId:
            return
        self.pendingHatEarPreview = None
        av = self.air.doId2do.get(avId)
        if (av and model and mode in (ToonDNA.HAT_EARS_DEFAULT, ToonDNA.HAT_EARS_SHOW, ToonDNA.HAT_EARS_HIDE)
                and ToonDNA.isValidAccessory(model, texture, color, ToonDNA.HAT)
                and av.hasAccessory(ToonDNA.HAT, model, texture, color)):
            self.pendingHatEarPreview = (model, texture, color, mode)

    def setDNA(self, hatIdx, hatTexture, hatColor, glassesIdx, glassesTexture, glassesColor,
               backpackIdx, backpackTexture, backpackColor, shoesIdx, shoesTexture, shoesColor,
               finished, which):
        avId = self.air.getAvatarIdFromSender()
        if avId != self.customerId:
            if self.customerId:
                self.air.writeServerEvent('suspicious', avId, 'DistributedTrunkAI.setDNA current customer %s' % self.customerId)
                self.notify.warning('customerId: %s, but got setDNA for: %s' % (self.customerId, avId))
            return

        av = self.air.doId2do.get(avId)
        if av is None:
            self.notify.warning('no av for avId: %d' % avId)
            return

        chosen = {
            ToonDNA.HAT: (hatIdx, hatTexture, hatColor),
            ToonDNA.GLASSES: (glassesIdx, glassesTexture, glassesColor),
            ToonDNA.BACKPACK: (backpackIdx, backpackTexture, backpackColor),
            ToonDNA.SHOES: (shoesIdx, shoesTexture, shoesColor),
        }

        if finished in (0, 2):
            for kind, accessory in chosen.items():
                if not av.checkAccessorySanity(kind, *accessory):
                    return
                # [CUSTOM - anywhere]: validate unoffered holiday accessory ownership
                if which & kind and ToonDNA.isUnofferedHolidayAccessory(kind, accessory[0], accessory[1]):
                    if not (ToonDNA.isValidAccessory(*accessory, kind) and av.isValidAccessorySetting(kind, *accessory)):
                        return

        if finished == 0:
            self.previewSlots |= which
            self.sendUpdate('setCustomerDNA', [
                avId, hatIdx, hatTexture, hatColor, glassesIdx, glassesTexture, glassesColor,
                backpackIdx, backpackTexture, backpackColor, shoesIdx, shoesTexture, shoesColor, which,
            ])
            return

        if finished == 1:
            self._restoreCustomerAccessories(av)
            self.deletedAccessories = []
        elif finished == 2:
            if self.ownerId != avId:
                self.air.writeServerEvent('suspicious', avId, 'Toon tried to take accessories that are not theirs.')
                return
            self.__commitAccessories(av, chosen, which)

        if self.timedOut == 1 or finished == 4:
            return
        if self.busy == avId:
            taskMgr.remove(self.uniqueName('clearMovie'))
            self.completePurchase(avId)
        else:
            self.air.writeServerEvent('suspicious', avId, 'DistributedTrunkAI.setDNA busy with %s' % self.busy)

    def __commitAccessories(self, av, chosen, which):
        # [CUSTOM - anywhere]: support unequipping to NONE without losing ownership,
        # slot-freeing ordering (equip before unequip), and hat ear visibility overrides.
        pendingDeletes = list(self.deletedAccessories)

        # 1) Equip non-NONE choices first so swapped-out or trashed items free trunk slots.
        for kind in self.ORDER:
            if not (which & kind) or chosen[kind] == NONE:
                continue
            getWorn, wear, _, _ = self.KINDS[kind]
            cur = tuple(getattr(av, getWorn)())
            trashKey = (kind, *cur)
            if trashKey in pendingDeletes:
                pendingDeletes.remove(trashKey)
                av.removeItemInAccessoriesList(kind, *chosen[kind])
                getattr(av, wear)(*chosen[kind])
            else:
                self.__wear(av, kind, chosen[kind])

        # 2) Apply remaining trash deletions.
        for kind, idx, tex, col in pendingDeletes:
            ditem = (idx, tex, col)
            getWorn, wear, _, _ = self.KINDS[kind]
            if tuple(getattr(av, getWorn)()) == ditem:
                getattr(av, wear)(*NONE)
            elif not av.removeItemInAccessoriesList(kind, *ditem):
                self.air.writeServerEvent('suspicious', av.doId, "av tried to delete accessory they don't own!")

        # 3) Unequip slots chosen as NONE without losing ownership.
        full = False
        for kind in self.ORDER:
            if which & kind and chosen[kind] == NONE and not self.__wear(av, kind, NONE):
                full = True
        if full:
            av.d_setSystemMessage(0, TTLocalizer.TrunkUnequipFull)

        # 4) Apply per-hat ear override and clear overrides for deleted hats no longer owned.
        pending = self.pendingHatEarPreview
        if which & ToonDNA.HAT and pending and pending[:3] == chosen[ToonDNA.HAT] == tuple(av.getHat()):
            av.updateHatEarOverride(pending[:3], pending[3])
        for kind, idx, tex, col in self.deletedAccessories:
            if kind == ToonDNA.HAT and not av.hasAccessory(ToonDNA.HAT, idx, tex, col):
                av.updateHatEarOverride((idx, tex, col), ToonDNA.HAT_EARS_DEFAULT)

        av.b_setHatList(av.getHatList())
        av.b_setGlassesList(av.getGlassesList())
        av.b_setBackpackList(av.getBackpackList())
        av.b_setShoesList(av.getShoesList())
        self.deletedAccessories = []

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

    def _restoreCustomerAccessories(self, av):
        if av is None:
            return
        if self.customerDNA:
            for i, kind in enumerate(self.ORDER):
                getWorn, wear, _, _ = self.KINDS[kind]
                if tuple(getattr(av, getWorn)()) != self.customerDNA[i]:
                    getattr(av, wear)(*self.customerDNA[i])
                elif self.previewSlots & kind:
                    getattr(av, 'd_' + wear[2:])(*self.customerDNA[i])
        else:
            for kind in self.ORDER:
                if self.previewSlots & kind:
                    getWorn, wear, _, _ = self.KINDS[kind]
                    getattr(av, 'd_' + wear[2:])(*getattr(av, getWorn)())

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
        if self.customerId == avId:
            taskMgr.remove(self.uniqueName('clearMovie'))
            toon = self.air.doId2do.get(avId)
            self._restoreCustomerAccessories(toon)
        if self.busy == avId:
            self.sendClearMovie(None)

    def __handleBootMessage(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' got booted ')
        if self.customerId == avId:
            toon = self.air.doId2do.get(avId)
            self._restoreCustomerAccessories(toon)
        self.sendClearMovie(None)

    def completePurchase(self, avId):
        self.busy = avId
        self.sendUpdate('setMovie', [ClosetGlobals.CLOSET_MOVIE_COMPLETE, avId, ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(None)

    def sendTimeoutMovie(self, task):
        toon = self.air.doId2do.get(self.customerId)
        self._restoreCustomerAccessories(toon)
        self.timedOut = 1
        self.sendUpdate('setMovie', [ClosetGlobals.CLOSET_MOVIE_TIMEOUT, self.busy, ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(None)
        return Task.done

    def sendClearMovie(self, task):
        self.ignoreAll()
        self.customerDNA = None
        self.customerId = None
        self.busy = 0
        self.timedOut = 0
        self.previewSlots = 0
        self.pendingHatEarPreview = None
        self.deletedAccessories = []
        self.hatList = []
        self.glassesList = []
        self.backpackList = []
        self.shoesList = []
        self.gender = ''
        self.sendUpdate('setMovie', [ClosetGlobals.CLOSET_MOVIE_CLEAR, 0, ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendUpdate('setState', [ClosetGlobals.CLOSED, 0, self.ownerId, self.gender, [], [], [], []])
        self.sendUpdate('setCustomerDNA', [0] * 14)
        self.ownerAv = None
        return Task.done
