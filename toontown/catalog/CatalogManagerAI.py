import os
import time
import traceback
from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectAI import DistributedObjectAI
from toontown.catalog import CatalogGenerator, CatalogItem
from toontown.catalog.CatalogToonStatueItem import CatalogToonStatueItem
from toontown.toonbase import ToontownGlobals

WEEK_MINUTES = 7 * 24 * 60
WATCH_PERIOD = 20.0
MAX_ON_ORDER = 20
# [CUSTOM - anywhere]: test mode accelerates catalog deliveries to 1 minute
TEST_DELIVERY_MINUTES = 1


def getDeliveryMinutes(item):
    # [CUSTOM - anywhere]: support instant delivery (catalog-instant-delivery=1) or 1-minute test delivery
    if simbase.config.GetBool('catalog-instant-delivery', 0):
        return 0
    minutes = item.getDeliveryTime()
    if os.environ.get('OT_CATALOG_TEST_DELIVERY') == '1' or simbase.config.GetBool('catalog-test-delivery', 0):
        return min(minutes, TEST_DELIVERY_MINUTES)
    return minutes


class CatalogManagerAI(DistributedObjectAI):
    """Gives each toon their catalog. A toon starts on week 1 the first time we see them with an empty catalog,
    then moves on one week every real week."""
    notify = DirectNotifyGlobal.directNotify.newCategory('CatalogManagerAI')

    def __init__(self, air):
        DistributedObjectAI.__init__(self, air)
        self.generator = CatalogGenerator.CatalogGenerator()

    def generate(self):
        DistributedObjectAI.generate(self)
        taskMgr.doMethodLater(WATCH_PERIOD, self.__watch, 'catalogManagerWatch')

    def __watch(self, task):
        now = time.time() / 60
        for av in list(self.air.doId2do.values()):
            if av.__class__.__name__ != 'DistributedToonAI' or not hasattr(av, 'weeklyCatalog'):
                continue
            self.__deliverOrders(av, now)
            self.__topUpPetTricks(av)
            week, nextTime = av.getCatalogSchedule()
            empty = len(av.weeklyCatalog) == 0 and len(av.monthlyCatalog) == 0
            if week == 0 or empty or (nextTime and now >= nextTime):
                try:
                    self.deliverCatalogFor(av)
                except Exception:
                    self.notify.warning('could not deliver a catalog to %s: %s' % (av.doId, traceback.format_exc()))
        return task.again

    def __topUpPetTricks(self, av):
        """A toon with a doodle can always find a trick to buy: if no trick they lack is on offer in their catalogs, put one in the weekly."""
        if getattr(av, 'petTrickPhraseOffered', False) or not getattr(av, 'petId', 0) or len(av.weeklyCatalog) + len(av.monthlyCatalog) == 0:
            return
        av.petTrickPhraseOffered = True
        from toontown.catalog.CatalogPetTrickItem import CatalogPetTrickItem, getAllPetTricks
        from toontown.catalog.CatalogItemList import CatalogItemList
        for catalog in (av.monthlyCatalog, av.weeklyCatalog, av.backCatalog):
            for item in catalog:
                if isinstance(item, CatalogPetTrickItem) and item.trickId not in av.petTrickPhrases:
                    return
        lacking = [item for item in getAllPetTricks() if item.trickId not in av.petTrickPhrases]
        if not lacking:
            return
        weekly = CatalogItemList(list(av.weeklyCatalog))
        weekly.append(lacking[0])
        av.b_setCatalog(av.monthlyCatalog, weekly, av.backCatalog)
        av.b_setCatalogNotify(ToontownGlobals.NewItems, av.mailboxNotify)
        self.notify.info('offered a pet trick to %s' % av.doId)

    def __deliverOrders(self, av, now):
        """Moves orders whose time has come from the toon's on-order lists into their mailbox."""
        hasOrders = len(av.onOrder) > 0 or len(av.onGiftOrder) > 0
        hasAwards = len(getattr(av, 'onAwardOrder', ())) > 0
        if not hasOrders and not hasAwards:
            return
        try:
            cutoff = int(now + 0.5)
            if hasOrders:
                delivered, remaining = av.onOrder.extractDeliveryItems(cutoff)
                gifts, giftsLeft = av.onGiftOrder.extractDeliveryItems(cutoff)
                if len(delivered) or len(gifts):
                    allDelivered = delivered + gifts
                    av.b_setMailboxContents(av.mailboxContents + allDelivered)
                    av.b_setBothSchedules(remaining, giftsLeft)
                    av.b_setCatalogNotify(av.catalogNotify, ToontownGlobals.NewItems)
                    self.notify.info('delivered %d orders (%d gifts) to %s' % (len(allDelivered), len(gifts), av.doId))
            if hasAwards:
                awards, awardsLeft = av.onAwardOrder.extractDeliveryItems(cutoff)
                if len(awards):
                    av.b_setAwardMailboxContents(av.awardMailboxContents + awards)
                    av.b_setAwardSchedule(awardsLeft)
                    av.b_setAwardNotify(ToontownGlobals.NewItems)
                    self.notify.info('delivered %d awards to %s' % (len(awards), av.doId))
        except Exception:
            self.notify.warning('could not deliver orders to %s: %s' % (av.doId, traceback.format_exc()))

    def findCatalogEntry(self, av, item):
        isToonStatue = isinstance(item, CatalogToonStatueItem)
        for lst, kind in (
            (av.monthlyCatalog, CatalogItem.CatalogTypeMonthly),
            (av.weeklyCatalog, CatalogItem.CatalogTypeWeekly),
            (av.backCatalog, CatalogItem.CatalogTypeBackorder),
        ):
            if isToonStatue:
                for candidate in lst:
                    if isinstance(candidate, CatalogToonStatueItem):
                        if candidate.startPoseIndex <= item.gardenIndex <= candidate.endPoseIndex:
                            return candidate, kind
            elif item in lst:
                return lst[lst.index(item)], kind
        return None, CatalogItem.CatalogTypeWeekly

    def purchaseItem(self, av, item, optional=-1):
        found, catalogType = self.findCatalogEntry(av, item)
        if found is None:
            return ToontownGlobals.P_NotInCatalog
        if found.loyaltyRequirement() > 0 and found.getDaysToGo(av) > 0:
            return ToontownGlobals.P_NotInCatalog
        if hasattr(found, 'noGarden') and found.noGarden(av):
            return ToontownGlobals.P_NotInCatalog
        if hasattr(found, 'isSkillTooLow') and found.isSkillTooLow(av):
            return ToontownGlobals.P_NotInCatalog
        if found.reachedPurchaseLimit(av):
            if item in av.mailboxContents:
                return ToontownGlobals.P_ItemInMailbox
            if item in av.onGiftOrder:
                return ToontownGlobals.P_ItemOnGiftOrder
            return ToontownGlobals.P_ReachedPurchaseLimit
        if len(av.onOrder) >= MAX_ON_ORDER:
            return ToontownGlobals.P_OnOrderListFull
        if len(av.mailboxContents) + len(av.onOrder) >= ToontownGlobals.MaxMailboxContents:
            return ToontownGlobals.P_MailboxFull

        price = found.getPrice(catalogType)
        emblemPrices = found.getEmblemPrices()
        if emblemPrices:
            if not av.isEnoughMoneyAndEmblemsToBuy(price, emblemPrices):
                return ToontownGlobals.P_NotEnoughMoney
        elif av.getTotalMoney() < price:
            return ToontownGlobals.P_NotEnoughMoney

        if price > 0:
            av.takeMoney(price)
        if emblemPrices:
            av.subtractEmblems(emblemPrices)

        item.saleItem = found.saleItem
        item.giftTag = None
        item.giftCode = 0

        mins = getDeliveryMinutes(found)
        if mins <= 0:
            # [CUSTOM - anywhere]: deliver immediately into mailbox when catalog-instant-delivery=1 or deliveryTime==0
            av.b_setMailboxContents(av.mailboxContents + [item])
            av.b_setCatalogNotify(av.catalogNotify, ToontownGlobals.NewItems)
            self.notify.info('%s bought %s for %s (instant delivery)' % (av.doId, item, price))
            return ToontownGlobals.P_ItemAvailable

        item.deliveryDate = int(time.time() / 60) + mins
        av.onOrder.append(item)
        av.b_setDeliverySchedule(av.onOrder)
        self.notify.info('%s bought %s for %s, arriving at minute %s' % (av.doId, item, price, item.deliveryDate))
        return ToontownGlobals.P_ItemOnOrder

    def validateGiftPurchase(self, av, item):
        found, catalogType = self.findCatalogEntry(av, item)
        if found is None:
            return ToontownGlobals.P_NotInCatalog, None, 0
        if not found.isGift():
            return ToontownGlobals.P_NotAGift, None, 0
        if found.loyaltyRequirement() > 0 or found.getEmblemPrices():
            return ToontownGlobals.P_NotAGift, None, 0
        price = found.getPrice(catalogType)
        if av.getTotalMoney() < price:
            return ToontownGlobals.P_NotEnoughMoney, None, 0
        return ToontownGlobals.P_ItemAvailable, found, price

    def isItemReleased(self, item):
        return True

    def startCatalog(self):
        av = self.air.doId2do.get(self.air.getAvatarIdFromSender())
        if av is not None:
            self.deliverCatalogFor(av)

    def deliverCatalogFor(self, av):
        now = int(time.time() / 60)
        week, nextTime = av.getCatalogSchedule()
        previousWeek = week
        if week == 0:
            week = 1
        elif nextTime and now >= nextTime:
            week += max(1, (now - nextTime) // WEEK_MINUTES + 1)
        monthly = self.generator.generateMonthlyCatalog(av, now)
        weekly = self.generator.generateWeeklyCatalog(av, week, monthly)
        back = self.generator.generateBackCatalog(av, week, previousWeek, weekly)
        av.b_setCatalog(monthly, weekly, back)
        av.b_setCatalogSchedule(week, now + WEEK_MINUTES)
        av.b_setCatalogNotify(ToontownGlobals.NewItems, av.mailboxNotify)
        self.notify.info('delivered catalog week %s to %s (%d monthly, %d weekly items)' % (week, av.doId, len(monthly), len(weekly)))
