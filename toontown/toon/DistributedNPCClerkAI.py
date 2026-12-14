from otp.ai.AIBaseGlobal import *
from direct.task.Task import Task
from panda3d.core import *
from .DistributedNPCToonBaseAI import *
from . import GagPresets

class DistributedNPCClerkAI(DistributedNPCToonBaseAI):

    def __init__(self, air, npcId):
        DistributedNPCToonBaseAI.__init__(self, air, npcId)
        self.timedOut = 0
        self.shoppingStamp = None
        self.lastRestock = None

    def delete(self):
        taskMgr.remove(self.uniqueName('clearMovie'))
        self.ignoreAll()
        DistributedNPCToonBaseAI.delete(self)

    def avatarEnter(self):
        avId = self.air.getAvatarIdFromSender()
        DistributedNPCToonBaseAI.avatarEnter(self)
        av = self.air.doId2do.get(avId)
        if av is None:
            self.notify.warning('toon isnt there! toon: %s' % avId)
            return
        if self.isBusy():
            self.freeAvatar(avId)
            return
        # A preset can discard extras without spending any pocket beans. The
        # stock broke shopping mode still disables ordinary individual buys.
        self.sendStartMovie(avId)

    def sendStartMovie(self, avId):
        self.busy = avId
        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])
        self.shoppingStamp = ClockDelta.globalClockDelta.getRealNetworkTime()
        self.lastRestock = None
        self.sendUpdate('setMovie', [NPCToons.PURCHASE_MOVIE_START,
         self.npcId,
         avId,
         self.shoppingStamp])
        taskMgr.doMethodLater(NPCToons.CLERK_COUNTDOWN_TIME, self.sendTimeoutMovie, self.uniqueName('clearMovie'))

    def sendTimeoutMovie(self, task):
        self.timedOut = 1
        self.sendUpdate('setMovie', [NPCToons.PURCHASE_MOVIE_TIMEOUT,
         self.npcId,
         self.busy,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(None)
        return Task.done

    def sendClearMovie(self, task):
        taskMgr.remove(self.uniqueName('clearMovie'))
        self.ignore(self.air.getAvatarExitEvent(self.busy))
        self.busy = 0
        self.timedOut = 0
        self.shoppingStamp = None
        self.lastRestock = None
        self.sendUpdate('setMovie', [NPCToons.PURCHASE_MOVIE_CLEAR,
         self.npcId,
         0,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        return Task.done

    def completePurchase(self, avId):
        self.busy = avId
        self.sendUpdate('setMovie', [NPCToons.PURCHASE_MOVIE_COMPLETE,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(None)
        return

    def setInventory(self, blob, newMoney, done):
        avId = self.air.getAvatarIdFromSender()
        if self.busy != avId:
            if self.busy != 0:
                self.air.writeServerEvent('suspicious', avId, 'DistributedNPCClerkAI.setInventory busy with %s' % self.busy)
                self.notify.warning('setInventory from unknown avId: %s busy: %s' % (avId, self.busy))
            return
        if avId in self.air.doId2do:
            av = self.air.doId2do[avId]
            newInventory = av.inventory.makeFromNetString(blob)
            currentMoney = av.getMoney()
            if av.inventory.validatePurchase(newInventory, currentMoney, newMoney):
                av.setMoney(newMoney)
                if done:
                    av.d_setInventory(av.inventory.makeNetString())
                    av.d_setMoney(newMoney)
            else:
                self.air.writeServerEvent('suspicious', avId, 'DistributedNPCClerkAI.setInventory invalid purchase')
                self.notify.warning('Avatar ' + str(avId) + ' attempted an invalid purchase.')
                av.d_setInventory(av.inventory.makeNetString())
                av.d_setMoney(av.getMoney())
        if self.timedOut:
            return
        if done:
            self.completePurchase(avId)

    def requestPresetRestock(self, shoppingStamp, requestId, mode, target, additions, removals, cost):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if not av or not av.inventory:
            return
        if (not avId or self.busy != avId or self.timedOut or self.shoppingStamp != shoppingStamp
                or av.getLocation() != self.getLocation()):
            self.sendUpdateToAvatarId(avId, 'presetRestockResult',
                                      [requestId, GagPresets.CLOSED, b'', 0])
            return
        if self.lastRestock and requestId <= self.lastRestock[0]:
            if requestId == self.lastRestock[0]:
                self.sendUpdateToAvatarId(avId, 'presetRestockResult', self.lastRestock)
            return

        quote = GagPresets.quote(av, target, mode)
        status = quote.status
        if status != GagPresets.INVALID and not quote.matches(additions, removals, cost):
            status = GagPresets.CHANGED
        if status == GagPresets.OK:
            av.b_setInventory(quote.inventory)
            # Use pocket beans only. The stock b_setMoney helper can override the amount in autoRich.
            av.setMoney(av.getMoney() - quote.cost)
            av.d_setMoney(av.getMoney())
        else:
            av.d_setInventory(av.getInventory())
            av.d_setMoney(av.getMoney())
        self.lastRestock = [requestId, status, av.getInventory(), av.getMoney()]
        self.sendUpdateToAvatarId(avId, 'presetRestockResult', self.lastRestock)

    def __handleUnexpectedExit(self, avId):
        if self.busy == avId:
            self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
            self.sendTimeoutMovie(None)
