import os
import time
import traceback
from . import DistributedFurnitureItemAI
from . import PhoneGlobals
from toontown.catalog import CatalogItem
from toontown.toonbase import ToontownGlobals
from toontown.catalog import CatalogItemList
from direct.distributed import ClockDelta
from direct.directnotify.DirectNotifyGlobal import *
from panda3d.core import *

MAX_ON_ORDER = 20
# [CUSTOM - anywhere]: test mode accelerates catalog deliveries to 1 minute
TEST_DELIVERY_MINUTES = 1


def deliveryMinutes(item):
    minutes = item.getDeliveryTime()
    if os.environ.get('OT_CATALOG_TEST_DELIVERY') == '1' or simbase.config.GetBool('catalog-test-delivery', 0):
        minutes = min(minutes, TEST_DELIVERY_MINUTES)
    return minutes


def sentCode(item):
    return ToontownGlobals.P_ItemOnOrder if deliveryMinutes(item) > 0 else ToontownGlobals.P_ItemAvailable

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

    def __purchase(self, av, item):
        # [CUSTOM - anywhere]: validate and queue catalog purchase against anywhere's CatalogManagerAI
        found, catalogType = None, CatalogItem.CatalogTypeWeekly
        for lst, kind in ((av.monthlyCatalog, CatalogItem.CatalogTypeMonthly),
                          (av.weeklyCatalog, CatalogItem.CatalogTypeWeekly),
                          (av.backCatalog, CatalogItem.CatalogTypeBackorder)):
            if item in lst:
                found, catalogType = lst[lst.index(item)], kind
                break
        if found is None:
            return ToontownGlobals.P_NotInCatalog
        if item in av.onOrder:
            return ToontownGlobals.P_ItemOnOrder
        if item in av.mailboxContents:
            return ToontownGlobals.P_ItemInMailbox
        if found.reachedPurchaseLimit(av):
            return ToontownGlobals.P_ReachedPurchaseLimit
        if len(av.onOrder) >= MAX_ON_ORDER:
            return ToontownGlobals.P_OnOrderListFull
        if len(av.mailboxContents) + len(av.onOrder) >= ToontownGlobals.MaxMailboxContents:
            return ToontownGlobals.P_MailboxFull
        price = found.getPrice(catalogType)
        if av.getTotalMoney() < price:
            return ToontownGlobals.P_NotEnoughMoney
        av.takeMoney(price)
        item.deliveryDate = int(time.time() / 60) + deliveryMinutes(found)
        item.giftTag = None
        av.onOrder.append(item)
        av.d_setDeliverySchedule(av.onOrder)
        self.notify.info('%s bought %s for %s, arriving at minute %s' % (av.doId, item, price, item.deliveryDate))
        return sentCode(found)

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
                retcode = self.__purchase(av, item)
            except Exception:
                self.notify.warning('purchase failed: %s' % traceback.format_exc())
                retcode = ToontownGlobals.P_NotInCatalog
        self.sendUpdateToAvatarId(avId, "requestPurchaseResponse", [context, retcode])

    def __giftCheck(self, av, item, targetId):
        found, catalogType = None, CatalogItem.CatalogTypeWeekly
        for lst, kind in ((av.monthlyCatalog, CatalogItem.CatalogTypeMonthly),
                          (av.weeklyCatalog, CatalogItem.CatalogTypeWeekly),
                          (av.backCatalog, CatalogItem.CatalogTypeBackorder)):
            if item in lst:
                found, catalogType = lst[lst.index(item)], kind
                break
        if found is None:
            return ToontownGlobals.P_NotInCatalog, None, 0
        if not found.isGift():
            return ToontownGlobals.P_NotAGift, None, 0
        friends = [f[0] if isinstance(f, (tuple, list)) else f for f in av.getFriendsList()]
        if targetId == av.doId or targetId not in friends:
            return ToontownGlobals.P_NotInCatalog, None, 0
        price = found.getPrice(catalogType)
        if av.getTotalMoney() < price:
            return ToontownGlobals.P_NotEnoughMoney, None, 0
        return ToontownGlobals.P_ItemAvailable, found, price

    def requestGiftPurchaseMessage(self, context, targetDoID, blob, optional):
        # [CUSTOM - anywhere]: deliver catalog gifts locally, across districts (DistributedDeliveryManagerAI.askToGift),
        # or into Astron DB for offline friends.
        sAvId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(sAvId)

        def respond(retcode):
            self.sendUpdateToAvatarId(sAvId, "requestGiftPurchaseResponse", [context, retcode])

        if av is None or self.busy != sAvId:
            self.air.writeServerEvent('suspicious', sAvId, 'DistributedPhoneAI.requestPurchaseMessage busy with %s' % (self.busy))
            self.notify.warning("Got unexpected purchase request from %s while busy with %s." % (sAvId, self.busy))
            return respond(ToontownGlobals.P_NotShopping)
        try:
            item = CatalogItem.getItem(blob, store = CatalogItem.Customization)
            retcode, found, price = self.__giftCheck(av, item, targetDoID)
            if retcode != ToontownGlobals.P_ItemAvailable:
                return respond(retcode)
            item.deliveryDate = int(time.time() / 60) + deliveryMinutes(found)
            item.giftTag = sAvId
            item.giftCode = 0
            target = self.air.doId2do.get(targetDoID)
            if target is not None:
                if len(target.mailboxContents) + len(target.onGiftOrder) >= ToontownGlobals.MaxMailboxContents:
                    return respond(ToontownGlobals.P_MailboxFull)
                if item in target.onGiftOrder or item in target.mailboxContents:
                    return respond(ToontownGlobals.P_ItemOnGiftOrder)
                av.takeMoney(price)
                target.onGiftOrder.append(item)
                target.sendUpdate('setGiftSchedule', [target.onGiftOrder.getBlob(CatalogItem.Customization | CatalogItem.DeliveryDate)])
                return respond(sentCode(item))
            mgr = getattr(self.air, 'deliveryManager', None)
            if mgr is None:
                return self.__giftToOffline(av, targetDoID, item, price, respond)

            def answered(code):
                try:
                    if code is None:
                        return self.__giftToOffline(av, targetDoID, item, price, respond)
                    if code != ToontownGlobals.P_ItemAvailable:
                        return respond(code)
                    av.takeMoney(price)
                    respond(sentCode(item))
                except Exception:
                    self.notify.warning('gift answer failed: %s' % traceback.format_exc())
                    respond(ToontownGlobals.P_NotInCatalog)

            mgr.askToGift(targetDoID, item, sAvId, price, answered)
        except Exception:
            self.notify.warning('gift purchase failed: %s' % traceback.format_exc())
            respond(ToontownGlobals.P_NotInCatalog)

    def __giftToOffline(self, av, targetId, item, price, respond):
        store = CatalogItem.Customization | CatalogItem.DeliveryDate

        def got(dclass, fields):
            try:
                if fields is None:
                    return respond(ToontownGlobals.P_NotInCatalog)
                old = fields.get('setGiftSchedule', (b'',))[0]
                gifts = CatalogItemList.CatalogItemList(old, store=store)
                if len(gifts) >= ToontownGlobals.MaxMailboxContents or item in gifts:
                    return respond(ToontownGlobals.P_MailboxFull)
                gifts.append(item)
                if av.getTotalMoney() < price:
                    return respond(ToontownGlobals.P_NotEnoughMoney)
                av.takeMoney(price)
                self.air.dbInterface.updateObject(self.air.dbId, targetId, dclass, {'setGiftSchedule': (gifts.getBlob(store),)})
                respond(sentCode(item))
            except Exception:
                self.notify.warning('offline gift failed: %s' % traceback.format_exc())
                respond(ToontownGlobals.P_NotInCatalog)

        self.air.dbInterface.queryObject(self.air.dbId, targetId, got, fieldNames=('setGiftSchedule',))
            
        

    def d_setMovie(self, mode, avId):
        timestamp = ClockDelta.globalClockDelta.getRealNetworkTime(bits = 32)
        self.sendUpdate("setMovie", [mode, avId, timestamp])
