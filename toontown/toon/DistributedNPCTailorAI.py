from otp.ai.AIBaseGlobal import *
from panda3d.core import *
from .DistributedNPCToonBaseAI import *
from . import ToonDNA
from direct.task.Task import Task
from toontown.estate import ClosetGlobals

class DistributedNPCTailorAI(DistributedNPCToonBaseAI):
    freeClothes = simbase.config.GetBool('free-clothes', 0)
    housingEnabled = simbase.config.GetBool('want-housing', 1)

    def __init__(self, air, npcId):
        DistributedNPCToonBaseAI.__init__(self, air, npcId)
        self.givesQuests = 0
        self.customerDNAs = {}
        return

    def getTailor(self):
        return 1

    def delete(self):
        taskMgr.remove(self.uniqueName('clearMovie'))
        self.ignoreAll()
        self.customerDNAs = {}
        DistributedNPCToonBaseAI.delete(self)
        return

    def avatarEnter(self):
        avId = self.air.getAvatarIdFromSender()
        if avId not in self.air.doId2do:
            self.notify.warning('Avatar: %s not found' % avId)
            return
        if self.isBusy(avId):
            self.freeAvatar(avId)
            return
        av = self.air.doId2do[avId]
        customerDNA = ToonDNA.ToonDNA()
        customerDNA.makeFromNetString(av.getDNAString())
        self.customerDNAs[avId] = customerDNA
        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])
        flag = NPCToons.PURCHASE_MOVIE_START_BROWSE
        if self.freeClothes:
            flag = NPCToons.PURCHASE_MOVIE_START
            if self.housingEnabled and self.isClosetAlmostFull(av):
                flag = NPCToons.PURCHASE_MOVIE_START_NOROOM
        elif self.air.questManager.hasTailorClothingTicket(av, self) == 1:
            flag = NPCToons.PURCHASE_MOVIE_START
            if self.housingEnabled and self.isClosetAlmostFull(av):
                flag = NPCToons.PURCHASE_MOVIE_START_NOROOM
        elif self.air.questManager.hasTailorClothingTicket(av, self) == 2:
            flag = NPCToons.PURCHASE_MOVIE_START
            if self.housingEnabled and self.isClosetAlmostFull(av):
                flag = NPCToons.PURCHASE_MOVIE_START_NOROOM
        self.sendShoppingMovie(avId, flag)
        DistributedNPCToonBaseAI.avatarEnter(self)

    def isClosetAlmostFull(self, av):
        numClothes = len(av.clothesTopsList) / 4 + len(av.clothesBottomsList) / 2
        if numClothes >= av.maxClothes - 1:
            return 1
        return 0

    def sendShoppingMovie(self, avId, flag):
        if avId not in self.busy:
            self.busy.append(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [flag,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.scheduleMovieTimeout(avId, NPCToons.TAILOR_COUNTDOWN_TIME, self.sendTimeoutMovie)

    def rejectAvatar(self, avId):
        self.notify.warning('rejectAvatar: should not be called by a Tailor!')

    def sendTimeoutMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        toon = self.air.doId2do.get(avId)
        customerDNA = self.customerDNAs.get(avId)
        if toon is not None and customerDNA:
            toon.b_setDNAString(customerDNA.makeNetString())
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.PURCHASE_MOVIE_TIMEOUT,
         self.npcId,
         avId,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(avId)
        return Task.done

    def sendClearMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.ignore(self.air.getAvatarExitEvent(avId))
        self.customerDNAs.pop(avId, None)
        self.cancelMovieTimeout(avId)
        self.ignore(self.air.getAvatarExitEvent(avId))
        self.busy.remove(avId)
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

    def setDNA(self, blob, finished, which):
        avId = self.air.getAvatarIdFromSender()
        customerDNA = self.customerDNAs.get(avId)
        if avId not in self.busy or customerDNA is None:
            return
        testDNA = ToonDNA.ToonDNA()
        if not testDNA.isValidNetString(blob):
            self.air.writeServerEvent('suspicious', avId, 'DistributedNPCTailorAI.setDNA: invalid dna: %s' % blob)
            return
        if avId in self.air.doId2do:
            av = self.air.doId2do[avId]
            if finished == 2 and which > 0:
                if self.air.questManager.removeClothingTicket(av, self) == 1 or self.freeClothes:
                    av.b_setDNAString(blob)
                    if which & ClosetGlobals.SHIRT:
                        if av.addToClothesTopsList(customerDNA.topTex, customerDNA.topTexColor, customerDNA.sleeveTex, customerDNA.sleeveTexColor) == 1:
                            av.b_setClothesTopsList(av.getClothesTopsList())
                        else:
                            self.notify.warning('NPCTailor: setDNA() - unable to save old tops - we exceeded the tops list length')
                    if which & ClosetGlobals.SHORTS:
                        if av.addToClothesBottomsList(customerDNA.botTex, customerDNA.botTexColor) == 1:
                            av.b_setClothesBottomsList(av.getClothesBottomsList())
                        else:
                            self.notify.warning('NPCTailor: setDNA() - unable to save old bottoms - we exceeded the bottoms list length')
                    self.air.writeServerEvent('boughtTailorClothes', avId, '%s|%s|%s' % (self.doId, which, customerDNA.asTuple()))
                else:
                    self.air.writeServerEvent('suspicious', avId, 'DistributedNPCTailorAI.setDNA bogus clothing ticket')
                    self.notify.warning('NPCTailor: setDNA() - client tried to purchase with bogus clothing ticket!')
                    if customerDNA:
                        av.b_setDNAString(customerDNA.makeNetString())
            elif finished == 1:
                if customerDNA:
                    av.b_setDNAString(customerDNA.makeNetString())
            else:
                self.sendUpdateToAvatarId(avId, 'setCustomerDNA', [avId, blob])
        else:
            self.notify.warning('no av for avId: %d' % avId)
        if finished == 0:
            return
        if avId in self.busy:
            self.cancelMovieTimeout(avId)
            self.completePurchase(avId)

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')
        customerDNA = self.customerDNAs.get(avId)
        if customerDNA is not None:
            try:
                netString = customerDNA.makeNetString()
                toon = self.air.doId2do.get(avId)
                if toon is not None:
                    toon.setDNAString(netString)
                self.air.dbInterface.updateObject(self.air.dbId, avId,
                                                  self.air.dclassesByName['DistributedToonAI'],
                                                  {'setDNAString': (netString,)})
            except Exception:
                import traceback
                self.notify.warning('could not save the look of toon %s: %s' % (avId, traceback.format_exc()))
        self.sendClearMovie(avId)
