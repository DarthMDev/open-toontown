import time
import traceback
from . import DistributedFurnitureItemAI
from . import PhoneGlobals
from toontown.catalog import CatalogItem
from toontown.catalog import CatalogItemList
from toontown.catalog.CatalogManagerAI import getDeliveryMinutes
from toontown.toon import ToonDNA
from toontown.toonbase import ToontownGlobals
from direct.distributed import ClockDelta
from direct.directnotify.DirectNotifyGlobal import *
from panda3d.core import *


def sentCode(found):
    return ToontownGlobals.P_ItemOnOrder if getDeliveryMinutes(found) > 0 else ToontownGlobals.P_ItemAvailable


class _OfflineGiftTargetProxy:
    """Lightweight avatar view over Astron DB fields for CatalogItem.reachedPurchaseLimit checks."""

    def __init__(self, fields):
        delivStore = CatalogItem.Customization | CatalogItem.DeliveryDate
        boxStore = CatalogItem.Customization

        def getVal(name, default):
            value = fields.get(name)
            return value[0] if value else default

        self.dna = ToonDNA.ToonDNA()
        dnaBlob = getVal('setDNAString', b'')
        if dnaBlob:
            self.dna.makeFromNetString(dnaBlob)

        self.onOrder = CatalogItemList.CatalogItemList(getVal('setDeliverySchedule', b''), store=delivStore)
        self.onGiftOrder = CatalogItemList.CatalogItemList(getVal('setGiftSchedule', b''), store=delivStore)
        self.mailboxContents = CatalogItemList.CatalogItemList(getVal('setMailboxContents', b''), store=boxStore)
        self.awardMailboxContents = CatalogItemList.CatalogItemList(getVal('setAwardMailboxContents', b''), store=boxStore)
        self.onAwardOrder = CatalogItemList.CatalogItemList(getVal('setAwardSchedule', b''), store=delivStore)

        self.clothesTopsList = list(getVal('setClothesTopsList', []))
        self.clothesBottomsList = list(getVal('setClothesBottomsList', []))
        self.hatList = list(getVal('setHatList', []))
        self.glassesList = list(getVal('setGlassesList', []))
        self.backpackList = list(getVal('setBackpackList', []))
        self.shoesList = list(getVal('setShoesList', []))

        hat = fields.get('setHat', (0, 0, 0))
        glasses = fields.get('setGlasses', (0, 0, 0))
        backpack = fields.get('setBackpack', (0, 0, 0))
        shoes = fields.get('setShoes', (0, 0, 0))
        self.hat = (hat[0], hat[1], hat[2]) if len(hat) >= 3 else (0, 0, 0)
        self.glasses = (glasses[0], glasses[1], glasses[2]) if len(glasses) >= 3 else (0, 0, 0)
        self.backpack = (backpack[0], backpack[1], backpack[2]) if len(backpack) >= 3 else (0, 0, 0)
        self.shoes = (shoes[0], shoes[1], shoes[2]) if len(shoes) >= 3 else (0, 0, 0)

        self.emoteAccess = list(getVal('setEmoteAccess', []))
        self.customMessages = list(getVal('setCustomMessages', []))
        self.petTrickPhrases = list(getVal('setPetTrickPhrases', []))
        self.fishingRod = getVal('setFishingRod', 0)
        self.gardenSpecials = list(getVal('setGardenSpecials', []))
        self.gardenStarted = getVal('setGardenStarted', 0)
        self.nametagStyle = getVal('setNametagStyle', 0)
        self.maxClothes = getVal('setMaxClothes', 10)
        self.maxAccessories = getVal('setMaxAccessories', 0)
        self.maxBankMoney = getVal('setMaxBankMoney', 1000)

    def getStyle(self):
        return self.dna

    def getHat(self):
        return self.hat

    def getGlasses(self):
        return self.glasses

    def getBackpack(self):
        return self.backpack

    def getShoes(self):
        return self.shoes

    def getFishingRod(self):
        return self.fishingRod

    def getGardenSpecials(self):
        return self.gardenSpecials

    def getGardenStarted(self):
        return self.gardenStarted

    def getNametagStyle(self):
        return self.nametagStyle

    def getMaxClothes(self):
        return self.maxClothes

    def getMaxAccessories(self):
        return self.maxAccessories

    def getMaxBankMoney(self):
        return self.maxBankMoney

class DistributedPhoneAI(DistributedFurnitureItemAI.DistributedFurnitureItemAI):

    notify = directNotify.newCategory('DistributedPhoneAI')

    defaultScale = 0.75

    def __init__(self, air, furnitureMgr, item):
        DistributedFurnitureItemAI.DistributedFurnitureItemAI.__init__(
            self, air, furnitureMgr, item)
        self.av = None
        self.busy = 0

        # Figure out the initial scale of the phone.  If the owner is
        # around, it will be scaled to match the owner; otherwise, it
        # will just be a default scale.
        scale = self.defaultScale
        ownerId = self.furnitureMgr.house.ownerId
        owner = self.air.doId2do.get(ownerId)
        if owner:
            animalStyle = owner.dna.getAnimal()
            scale = ToontownGlobals.toonBodyScales[animalStyle]

        self.initialScale = (scale, scale, scale)
        

    def getInitialScale(self):
        return self.initialScale

    def delete(self):
        self.notify.debug("delete()")
        self.ignoreAll()
        DistributedFurnitureItemAI.DistributedFurnitureItemAI.delete(self)

    def freeAvatar(self, avId):
        # Free this avatar, probably because he requested interaction while
        # I was busy. This can happen when two avatars request interaction
        # at the same time. The AI will accept the first, sending a setMovie,
        # and free the second
        self.sendUpdateToAvatarId(avId, "freeAvatar", [])
        return

    def avatarEnter(self):
        self.notify.debug("avatarEnter")
        avId = self.air.getAvatarIdFromSender()
        # this avatar has come within range
        self.notify.debug("avatarEnter: %s" % (avId))

        # If we are busy, free this new avatar
        if self.busy:
            self.notify.debug("already busy with: %s" % (self.busy))
            self.freeAvatar(avId)
            return

        # Fetch the actual avatar object
        av = self.air.doId2do.get(avId)        
        if not av:
            self.air.writeServerEvent('suspicious', avId, 'DistributedPhoneAI.avatarEnter unknown')
            self.notify.warning("av %s not in doId2do tried to pick up phone" % (avId))
            return

        # Flag us as busy with this avatar Id
        self.busy = avId
        self.av = av

        # Handle unexpected exit
        self.acceptOnce(self.air.getAvatarExitEvent(avId),
                        self.__handleUnexpectedExit, extraArgs=[avId])
        self.acceptOnce("bootAvFromEstate-"+str(avId),
                        self.__handleBootMessage, extraArgs=[avId])

        # Update the quest manager. Yes, there are phone quests.
        self.air.questManager.toonUsedPhone(self.av)

        # We don't care who the owner of the phone is--anyone can use
        # any phone.
        if len(av.weeklyCatalog) + len(av.monthlyCatalog) + len(av.backCatalog) != 0:
            self.lookupHouse()
            
        else:
            # No catalog yet.
            self.d_setMovie(PhoneGlobals.PHONE_MOVIE_EMPTY, avId)
            self.sendClearMovie()

    def setNewScale(self, sx, sy, sz):
        # A client, presumably the avatar at the phone, is telling us
        # what scale the phone will be if anyone asks.
        avId = self.air.getAvatarIdFromSender()

        # Sanity check the parameters; ignore requests from unexpected
        # clients or unreasonable scales.
        if self.busy == avId:
            if (sx >= 0.25 or sy >= 0.25 or sz >= 0.25):
                # If it passes, store it.
                self.initialScale = (sx, sy, sz)
                self.sendUpdate("setInitialScale", [sx, sy, sz])

    def lookupHouse(self):
        # Looks up the avatar's house information so we can figure out
        # how much stuff is in the attic.  We need to tell this
        # information to the client so it can warn the user if he's in
        # danger of overfilling it.

        if not self.av.houseId:
            self.notify.warning("Avatar %s has no houseId." % (self.av.doId))
            self.sendCatalog(0)
            return

        # Maybe the house is already instantiated.  This will be true
        # when the avatar is calling from his own house, for instance.
        house = self.air.doId2do.get(self.av.houseId)
        if house:
            assert(self.notify.debug("House %s is already instantiated." % (self.av.houseId)))
            numAtticItems = len(house.atticItems) + len(house.atticWallpaper) + len(house.atticWindows)
            numHouseItems = numAtticItems + len(house.interiorItems)
            self.sendCatalog(numHouseItems)
            return

        # All right, we have to query the Astron database to get the attic
        # information.
        self.notify.debug("Querying database for house %s." % (self.av.houseId))
        self.air.dbInterface.queryObject(
            self.air.dbId, self.av.houseId, self.__gotHouse,
            fieldNames=('setAtticItems', 'setAtticWallpaper', 'setAtticWindows', 'setInteriorItems'))

    def __gotHouse(self, dclass, fields):
        if self.av is None:
            return
        if fields is None:
            self.notify.warning("House %s for avatar %s does not exist!" % (self.av.houseId, self.av.doId))
            self.sendCatalog(0)
            return

        atticItems = []
        atticWallpaper = []
        atticWindows = []
        interiorItems = []

        blob = fields.get('setAtticItems', (b'',))[0]
        if blob:
            atticItems = CatalogItemList.CatalogItemList(blob, store = CatalogItem.Customization)
        blob = fields.get('setAtticWallpaper', (b'',))[0]
        if blob:
            atticWallpaper = CatalogItemList.CatalogItemList(blob, store = CatalogItem.Customization)
        blob = fields.get('setAtticWindows', (b'',))[0]
        if blob:
            atticWindows = CatalogItemList.CatalogItemList(blob, store = CatalogItem.Customization)
        blob = fields.get('setInteriorItems', (b'',))[0]
        if blob:
            interiorItems = CatalogItemList.CatalogItemList(blob, store = CatalogItem.Location | CatalogItem.Customization)

        # Finally we're ready to tell the user what he needs to know.
        numAtticItems = len(atticItems) + len(atticWallpaper) + len(atticWindows)
        numHouseItems = numAtticItems + len(interiorItems)
        self.sendCatalog(numHouseItems)
            

    def sendCatalog(self, numHouseItems):
        # Send the setMovie command to the user to tell him to open up
        # his catalog.  But first, tell him how much stuff he's got in
        # his house.
        self.sendUpdateToAvatarId(self.av.doId, "setLimits", [numHouseItems])

        # Now open the catalog up on the client.
        self.d_setMovie(PhoneGlobals.PHONE_MOVIE_PICKUP, self.av.doId)
        
        # The avatar has seen his catalog now.
        if self.av.catalogNotify == ToontownGlobals.NewItems:
            self.av.b_setCatalogNotify(ToontownGlobals.OldItems, self.av.mailboxNotify)


    def avatarExit(self):
        self.notify.debug("avatarExit")
        avId = self.air.getAvatarIdFromSender()

        if self.busy == avId:
            self.d_setMovie(PhoneGlobals.PHONE_MOVIE_HANGUP, self.av.doId)
            self.sendClearMovie()
        else:
            self.freeAvatar(avId)

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
        self.sendClearMovie()

    def __handleBootMessage(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' got booted ')
        self.sendClearMovie()
        
    def sendClearMovie(self):
        assert(self.notify.debug('sendClearMovie()'))
        # Ignore unexpected exits on whoever I was busy with
        self.ignoreAll()
        self.busy = 0
        self.av = None
        self.d_setMovie(PhoneGlobals.PHONE_MOVIE_CLEAR, 0)

    def requestPurchaseMessage(self, context, blob, optional):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None or self.busy != avId:
            self.air.writeServerEvent('suspicious', avId, 'DistributedPhoneAI.requestPurchaseMessage busy with %s' % (self.busy))
            self.notify.warning("Got unexpected purchase request from %s while busy with %s." % (avId, self.busy))
            retcode = ToontownGlobals.P_NotShopping
        else:
            try:
                item = CatalogItem.getItem(blob, store = CatalogItem.Customization)
                # [CUSTOM - anywhere]: validate and queue catalog purchase via anywhere's CatalogManagerAI
                retcode = self.air.catalogManager.purchaseItem(av, item, optional)
            except Exception:
                self.notify.warning('purchase failed: %s' % traceback.format_exc())
                retcode = ToontownGlobals.P_NotInCatalog
        self.sendUpdateToAvatarId(avId, "requestPurchaseResponse", [context, retcode])

    def _checkRecipientLimitAndFit(self, item, found, target):
        style = target.getStyle() if hasattr(target, 'getStyle') else getattr(target, 'dna', None)
        gender = style.getGender() if style is not None else None
        if (found.forBoysOnly() and gender == 'f') or (found.forGirlsOnly() and gender == 'm'):
            return ToontownGlobals.P_WillNotFit
        if found.reachedPurchaseLimit(target):
            if item in target.onGiftOrder:
                return ToontownGlobals.P_ItemOnGiftOrder
            if item in target.mailboxContents:
                return ToontownGlobals.P_ItemInMailbox
            return ToontownGlobals.P_ReachedPurchaseLimit
        if len(target.mailboxContents) + len(target.onGiftOrder) + len(target.onOrder) >= ToontownGlobals.MaxMailboxContents:
            return ToontownGlobals.P_MailboxFull
        return ToontownGlobals.P_ItemAvailable

    def requestGiftPurchaseMessage(self, context, targetDoID, blob, optional):
        # [CUSTOM - anywhere]: deliver catalog gifts locally (friends & same-account family),
        # across districts (DistributedDeliveryManagerAI.askToGift), or into Astron DB for offline recipients.
        sAvId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(sAvId)

        def respond(retcode):
            self.sendUpdateToAvatarId(sAvId, "requestGiftPurchaseResponse", [context, retcode])

        if av is None or self.busy != sAvId:
            self.air.writeServerEvent('suspicious', sAvId, 'DistributedPhoneAI.requestPurchaseMessage busy with %s' % (self.busy))
            self.notify.warning("Got unexpected purchase request from %s while busy with %s." % (sAvId, self.busy))
            return respond(ToontownGlobals.P_NotShopping)
        if not targetDoID or targetDoID == av.doId:
            return respond(ToontownGlobals.P_NotInCatalog)

        try:
            item = CatalogItem.getItem(blob, store = CatalogItem.Customization)
            retcode, found, price = self.air.catalogManager.validateGiftPurchase(av, item)
            if retcode != ToontownGlobals.P_ItemAvailable:
                return respond(retcode)

            item.saleItem = found.saleItem
            mins = getDeliveryMinutes(found)
            item.deliveryDate = int(time.time() / 60) + mins
            item.giftTag = sAvId
            item.giftCode = 0

            friends = [f[0] if isinstance(f, (tuple, list)) else f for f in av.getFriendsList()]
            isFriend = targetDoID in friends

            target = self.air.doId2do.get(targetDoID)
            if target is not None:
                isFamily = getattr(target, 'DISLid', None) is not None and getattr(target, 'DISLid', None) == getattr(av, 'DISLid', -1)
                if not isFriend and not isFamily:
                    return respond(ToontownGlobals.P_NotInCatalog)
                limitCode = self._checkRecipientLimitAndFit(item, found, target)
                if limitCode != ToontownGlobals.P_ItemAvailable:
                    return respond(limitCode)
                if price > 0:
                    av.takeMoney(price)
                if mins <= 0:
                    target.b_setMailboxContents(target.mailboxContents + [item])
                    target.b_setCatalogNotify(target.catalogNotify, ToontownGlobals.NewItems)
                else:
                    target.onGiftOrder.append(item)
                    if hasattr(target, 'b_setGiftSchedule'):
                        target.b_setGiftSchedule(target.onGiftOrder)
                    else:
                        target.sendUpdate('setGiftSchedule', [target.onGiftOrder.getBlob(CatalogItem.Customization | CatalogItem.DeliveryDate)])
                return respond(sentCode(found))

            if not isFriend:
                # Family member may be in another district or offline: verify via Astron DB that target belongs to sender's account.
                def checkedFamily(dclass, fields):
                    if dclass is None or dclass.getName() != 'DistributedToon' or not fields:
                        self.air.writeServerEvent('suspicious', sAvId, 'Attempted to buy a gift for %s which is not a toon' % (targetDoID,))
                        return respond(ToontownGlobals.P_NotInCatalog)
                    targetDisl = fields.get('setDISLid', (None,))[0]
                    if targetDisl is None or targetDisl != getattr(av, 'DISLid', -1):
                        return respond(ToontownGlobals.P_NotInCatalog)
                    self.__dispatchRemoteGift(av, targetDoID, item, found, price, respond)

                self.air.dbInterface.queryObject(self.air.dbId, targetDoID, checkedFamily, fieldNames=('setDISLid',))
                return

            self.__dispatchRemoteGift(av, targetDoID, item, found, price, respond)
        except Exception:
            self.notify.warning('gift purchase failed: %s' % traceback.format_exc())
            respond(ToontownGlobals.P_NotInCatalog)

    def __dispatchRemoteGift(self, av, targetDoID, item, found, price, respond):
        mgr = getattr(self.air, 'deliveryManager', None)
        if mgr is None:
            return self.__giftToOffline(av, targetDoID, item, found, price, respond)

        def answered(code):
            try:
                if code is None:
                    return self.__giftToOffline(av, targetDoID, item, found, price, respond)
                if code != ToontownGlobals.P_ItemAvailable:
                    return respond(code)
                if price > 0:
                    av.takeMoney(price)
                respond(sentCode(found))
            except Exception:
                self.notify.warning('gift answer failed: %s' % traceback.format_exc())
                respond(ToontownGlobals.P_NotInCatalog)

        mgr.askToGift(targetDoID, item, av.doId, price, answered)

    def __giftToOffline(self, av, targetId, item, found, price, respond):
        delivStore = CatalogItem.Customization | CatalogItem.DeliveryDate
        boxStore = CatalogItem.Customization
        fieldNames = (
            'setDISLid', 'setDNAString', 'setMailboxContents', 'setDeliverySchedule',
            'setGiftSchedule', 'setAwardMailboxContents', 'setAwardSchedule',
            'setCatalogNotify', 'setClothesTopsList', 'setClothesBottomsList',
            'setHatList', 'setGlassesList', 'setBackpackList', 'setShoesList',
            'setHat', 'setGlasses', 'setBackpack', 'setShoes',
            'setEmoteAccess', 'setCustomMessages', 'setPetTrickPhrases',
            'setFishingRod', 'setGardenSpecials', 'setGardenStarted',
            'setNametagStyle', 'setMaxClothes', 'setMaxAccessories', 'setMaxBankMoney',
        )

        def got(dclass, fields):
            try:
                if dclass is None or dclass.getName() != 'DistributedToon' or not fields:
                    self.air.writeServerEvent('suspicious', av.doId, 'Attempted to buy a gift for %s which is not a toon' % (targetId,))
                    return respond(ToontownGlobals.P_NotInCatalog)
                proxy = _OfflineGiftTargetProxy(fields)
                limitCode = self._checkRecipientLimitAndFit(item, found, proxy)
                if limitCode != ToontownGlobals.P_ItemAvailable:
                    return respond(limitCode)
                if av.getTotalMoney() < price:
                    return respond(ToontownGlobals.P_NotEnoughMoney)
                if price > 0:
                    av.takeMoney(price)
                if getDeliveryMinutes(found) <= 0:
                    proxy.mailboxContents.append(item)
                    catalogNotify = fields.get('setCatalogNotify', (0, 0))[0]
                    updates = {
                        'setMailboxContents': (proxy.mailboxContents.getBlob(boxStore),),
                        'setCatalogNotify': (catalogNotify, ToontownGlobals.NewItems),
                    }
                else:
                    proxy.onGiftOrder.append(item)
                    updates = {'setGiftSchedule': (proxy.onGiftOrder.getBlob(delivStore),)}
                self.air.dbInterface.updateObject(self.air.dbId, targetId, dclass, updates)
                respond(sentCode(found))
            except Exception:
                self.notify.warning('offline gift failed: %s' % traceback.format_exc())
                respond(ToontownGlobals.P_NotInCatalog)

        self.air.dbInterface.queryObject(self.air.dbId, targetId, got, fieldNames=fieldNames)
            
        

    def d_setMovie(self, mode, avId):
        timestamp = ClockDelta.globalClockDelta.getRealNetworkTime(bits = 32)
        self.sendUpdate("setMovie", [mode, avId, timestamp])
