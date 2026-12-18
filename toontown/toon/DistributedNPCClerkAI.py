from otp.ai.AIBaseGlobal import *
from direct.task.Task import Task
from panda3d.core import *
from .DistributedNPCToonBaseAI import *
from . import GagPresets

class DistributedNPCClerkAI(DistributedNPCToonBaseAI):

    def __init__(self, air, npcId):
        DistributedNPCToonBaseAI.__init__(self, air, npcId)
        self.shoppingStamps = {}
        self.lastRestocks = {}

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
        if self.isBusy(avId):
            self.freeAvatar(avId)
            return
        # A preset can discard extras without spending any pocket beans.
        self.sendStartMovie(avId)

    def sendStartMovie(self, avId):
        if avId not in self.busy:
            self.busy.append(avId)
        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])
        self.shoppingStamps[avId] = ClockDelta.globalClockDelta.getRealNetworkTime()
        self.lastRestocks.pop(avId, None)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.PURCHASE_MOVIE_START,
         self.npcId,
         avId,
         self.shoppingStamps[avId]])
        self.scheduleMovieTimeout(avId, NPCToons.CLERK_COUNTDOWN_TIME, self.sendTimeoutMovie)

    def sendTimeoutMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.PURCHASE_MOVIE_TIMEOUT,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(avId)
        return Task.done

    def sendClearMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.cancelMovieTimeout(avId)
        self.ignore(self.air.getAvatarExitEvent(avId))
        self.busy.remove(avId)
        self.shoppingStamps.pop(avId, None)
        self.lastRestocks.pop(avId, None)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.PURCHASE_MOVIE_CLEAR,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        return Task.done

    def completePurchase(self, avId):
        if avId not in self.busy:
            self.busy.append(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.PURCHASE_MOVIE_COMPLETE,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(avId)
        return

    def setInventory(self, blob, newMoney, done):
        avId = self.air.getAvatarIdFromSender()
        if avId not in self.busy:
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
        if done:
            self.cancelMovieTimeout(avId)
            self.completePurchase(avId)

    def requestPresetRestock(self, shoppingStamp, requestId, mode, target, additions, removals, cost):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if not av or not av.inventory:
            return
        if (not avId or avId not in self.busy or self.shoppingStamps.get(avId) != shoppingStamp
                or av.getLocation() != self.getLocation()):
            self.sendUpdateToAvatarId(avId, 'presetRestockResult',
                                      [requestId, GagPresets.CLOSED, b'', 0])
            return
        lastRestock = self.lastRestocks.get(avId)
        if lastRestock and requestId <= lastRestock[0]:
            if requestId == lastRestock[0]:
                self.sendUpdateToAvatarId(avId, 'presetRestockResult', lastRestock)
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
        self.lastRestocks[avId] = [requestId, status, av.getInventory(), av.getMoney()]
        self.sendUpdateToAvatarId(avId, 'presetRestockResult', self.lastRestocks[avId])

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
        self.sendTimeoutMovie(avId)
        return
