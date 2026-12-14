"""Gifts between districts.

A toon buys a gift for a friend from the phone in their own district. When the friend is playing in ANOTHER district, writing the
gift into the database does not work: the friend's own district keeps the toon in memory and would overwrite it the next time it
saves. So the buyer's district asks every district (this object is a global one, every district listens on its channel) and the one
the friend is in puts the gift on their order and answers. If nobody answers in a few seconds, the friend is not playing and the
buyer's district writes the gift into the database instead (DistributedPhoneAI.__giftToOffline)."""
import time
import traceback

from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobalAI import DistributedObjectGlobalAI
from toontown.catalog import CatalogBeanItem, CatalogItem, CatalogItemList
from toontown.toonbase import ToontownGlobals

STORE = CatalogItem.Customization | CatalogItem.DeliveryDate
MAILBOX_STORE = CatalogItem.Customization
ANSWER_WAIT = 4.0


class DistributedDeliveryManagerAI(DistributedObjectGlobalAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedDeliveryManagerAI')

    def __init__(self, air):
        DistributedObjectGlobalAI.__init__(self, air)
        self.nextContext = 1
        self.waiting = {}            # context -> callback(result code or None for "nobody answered")

    def requestAck(self):
        # Answer CatalogScreen.show() so client enables giftToggle on Astron instead of timing out.
        avId = self.air.getAvatarIdFromSender()
        if avId in self.air.doId2do:
            self.sendUpdateToAvatarId(avId, 'returnAck', [])

    def hello(self, message):
        avId = self.air.getAvatarIdFromSender()
        if avId in self.air.doId2do:
            self.sendUpdateToAvatarId(avId, 'helloResponse', [message])

    def sendDeliverGifts(self, avId, now):
        # No-op hook for DistributedToonAI.__tellGiftsDelivered (delivery tracking lives on the avatar in Astron).
        return

    def askToGift(self, targetId, item, senderId, price, callback):
        """Ask the other districts to put `item` on the gift order of `targetId`. callback(retcode) is called once: with a
        ToontownGlobals.P_* code when a district answered, or with None when none did."""
        context = self.nextContext
        self.nextContext += 1
        self.waiting[context] = callback
        blob = CatalogItemList.CatalogItemList([item], store=STORE).getBlob(STORE)
        self.sendUpdate('addGift', [targetId, blob, senderId, price, context])
        taskMgr.doMethodLater(ANSWER_WAIT, self.__noAnswer, 'gift-wait-%d' % context, extraArgs=[context])

    def __noAnswer(self, context):
        self.__finish(context, None)

    def __finish(self, context, code):
        callback = self.waiting.pop(context, None)
        taskMgr.remove('gift-wait-%d' % context)
        if callback is not None:
            try:
                callback(code)
            except Exception:
                self.notify.warning('gift answer failed: %s' % traceback.format_exc())

    # ---- the district the friend is in: another district asks (addGift), this one answers
    def addGift(self, targetId, blob, senderId, price, context):
        target = self.air.doId2do.get(targetId)
        if target is None or not hasattr(target, 'onGiftOrder'):
            return                                   # the friend is not in this district: another one answers
        try:
            items = CatalogItemList.CatalogItemList(blob, store=STORE)
            if len(items) != 1:
                raise ValueError('expected one item')
            item = items[0]
        except Exception:
            self.notify.warning('bad gift from district: %s' % traceback.format_exc())
            return self.__answer(context, targetId, ToontownGlobals.P_NotInCatalog)

        style = target.getStyle() if hasattr(target, 'getStyle') else getattr(target, 'dna', None)
        gender = style.getGender() if style is not None else None
        if (item.forBoysOnly() and gender == 'f') or (item.forGirlsOnly() and gender == 'm'):
            return self.__answer(context, targetId, ToontownGlobals.P_WillNotFit)

        if item.reachedPurchaseLimit(target):
            if item in target.onGiftOrder:
                return self.__answer(context, targetId, ToontownGlobals.P_ItemOnGiftOrder)
            if item in target.mailboxContents:
                return self.__answer(context, targetId, ToontownGlobals.P_ItemInMailbox)
            return self.__answer(context, targetId, ToontownGlobals.P_ReachedPurchaseLimit)

        onOrderLen = len(getattr(target, 'onOrder', ()))
        if len(target.mailboxContents) + len(target.onGiftOrder) + onOrderLen >= ToontownGlobals.MaxMailboxContents:
            return self.__answer(context, targetId, ToontownGlobals.P_MailboxFull)

        nowMinutes = int(time.time() / 60)
        if item.deliveryDate is not None and item.deliveryDate <= nowMinutes:
            target.b_setMailboxContents(target.mailboxContents + [item])
            target.b_setCatalogNotify(target.catalogNotify, ToontownGlobals.NewItems)
        else:
            target.onGiftOrder.append(item)
            if hasattr(target, 'b_setGiftSchedule'):
                target.b_setGiftSchedule(target.onGiftOrder)
            else:
                target.sendUpdate('setGiftSchedule', [target.onGiftOrder.getBlob(STORE)])
        self.air.writeServerEvent('giftDelivered', senderId, '%d to %d across districts, price %d' % (context, targetId, price))
        self.__answer(context, targetId, ToontownGlobals.P_ItemAvailable)

    def __answer(self, context, targetId, retcode):
        self.sendUpdate('receiveAcceptPurchaseGift' if retcode == ToontownGlobals.P_ItemAvailable else 'receiveRejectPurchaseGift',
                        [context, targetId, retcode] if retcode == ToontownGlobals.P_ItemAvailable else [context, targetId, retcode, 0])

    # ---- the buyer's district: the answer comes back
    def receiveAcceptPurchaseGift(self, context, targetId, retcode):
        self.__finish(context, ToontownGlobals.P_ItemAvailable)

    def receiveRejectPurchaseGift(self, context, targetId, retcode, extra):
        self.__finish(context, retcode)

    # ---- bean bonus / party refund mailbox delivery (online in district or offline in Astron DB)
    def __deliverBeanMailboxItem(self, avId, amount, tagCode):
        amount = int(amount or 0)
        if amount <= 0:
            return
        item = CatalogBeanItem.CatalogBeanItem(amount, tagCode=tagCode)
        # giftTag=0 causes CatalogItem to encode giftCode so MailboxScreen renders RAT / party refund text.
        item.giftTag = 0
        target = self.air.doId2do.get(avId)
        if target is not None and hasattr(target, 'mailboxContents'):
            if len(target.mailboxContents) >= ToontownGlobals.MaxMailboxContents:
                self.notify.warning('mailbox full for %s; could not deliver %s beans' % (avId, amount))
                return
            target.b_setMailboxContents(target.mailboxContents + [item])
            target.b_setCatalogNotify(target.catalogNotify, ToontownGlobals.NewItems)
            return

        def got(dclass, fields):
            if dclass is None or not fields:
                return
            old = fields.get('setMailboxContents', (b'',))[0]
            mailbox = CatalogItemList.CatalogItemList(old, store=MAILBOX_STORE)
            if len(mailbox) >= ToontownGlobals.MaxMailboxContents:
                self.notify.warning('offline mailbox full for %s; could not deliver %s beans' % (avId, amount))
                return
            mailbox.append(item)
            catalogNotify = fields.get('setCatalogNotify', (0, 0))[0]
            self.air.dbInterface.updateObject(
                self.air.dbId, avId, dclass,
                {
                    'setMailboxContents': (mailbox.getBlob(MAILBOX_STORE),),
                    'setCatalogNotify': (catalogNotify, ToontownGlobals.NewItems),
                })

        self.air.dbInterface.queryObject(
            self.air.dbId, avId, got,
            dclass=self.air.dclassesByName['DistributedToonAI'],
            fieldNames=('setMailboxContents', 'setCatalogNotify'))

    def giveBeanBonus(self, avId, beanBonus):
        self.__deliverBeanMailboxItem(avId, beanBonus, ToontownGlobals.GIFT_RAT)

    def givePartyRefund(self, avId, startTime, partyId, status, refund):
        self.__deliverBeanMailboxItem(avId, refund, ToontownGlobals.GIFT_partyrefund)
