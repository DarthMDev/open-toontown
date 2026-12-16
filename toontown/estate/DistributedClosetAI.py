from otp.ai.AIBaseGlobal import *
from panda3d.core import *
from direct.directnotify import DirectNotifyGlobal
from direct.fsm import ClassicFSM
from direct.distributed import ClockDelta
from . import DistributedFurnitureItemAI
from direct.task.Task import Task
from direct.fsm import State
from toontown.toon import ToonDNA
from . import ClosetGlobals

class DistributedClosetAI(DistributedFurnitureItemAI.DistributedFurnitureItemAI):

    if __debug__:
        notify = DirectNotifyGlobal.directNotify.newCategory('DistributedClosetAI')

    def __init__(self, air, furnitureMgr, item):
        DistributedFurnitureItemAI.DistributedFurnitureItemAI.__init__(
            self, air, furnitureMgr, item)
        self.ownerId = self.furnitureMgr.house.ownerId
        self.ownerAv = None
        self.timedOut = 0
        self.busy = 0
        self.customerDNA = None
        self.customerId = None
        self.deletedTops = []
        self.deletedBottoms = []
        self.ownerTops = ()
        self.ownerBottoms = ()
        self.holidayPreview = False

    def delete(self):
        self.notify.debug("delete()")
        self.ignoreAll()
        self.customerDNA = None
        self.customerId = None
        if hasattr(self, 'deletedTops'):
            del self.deletedTops
        if hasattr(self, 'deletedBottoms'):
            del self.deletedBottoms
        taskMgr.remove(self.uniqueName('clearMovie'))
        DistributedFurnitureItemAI.DistributedFurnitureItemAI.delete(self)

    def freeAvatar(self, avId):
        self.notify.debug("freeAvatar %d" % avId)
        # Free this avatar, probably because he requested interaction while
        # I was busy. This can happen when two avatars request interaction
        # at the same time. The AI will accept the first, sending a setMovie,
        # and free the second
        self.sendUpdateToAvatarId(avId, "freeAvatar", [])

    def enterAvatar(self):
        self.notify.debug("enterAvatar")
        avId = self.air.getAvatarIdFromSender()
        # this avatar has come within range
        assert(self.debugPrint("avatar opening closet: " + str(avId)))

        # If the closet is already being used, free this avatar
        if self.busy > 0:
            self.freeAvatar(avId)
            return
        
        # Store the original customer DNA so we can revert if a disconnect
        # happens
        av = self.air.doId2do.get(avId)
        if not av:
            return #something has gone horridly wrong lets not crash the ai
        self.customerDNA = ToonDNA.ToonDNA()
        self.customerDNA.makeFromNetString(av.getDNAString())
        self.customerId = avId
        self.busy = avId
        self.holidayPreview = False
        self.deletedTops = []
        self.deletedBottoms = []

        # Handle unexpected exit
        self.acceptOnce(self.air.getAvatarExitEvent(avId),
                        self.__handleUnexpectedExit, extraArgs=[avId])
        self.acceptOnce("bootAvFromEstate-"+str(avId),
                        self.__handleBootMessage, extraArgs=[avId])

        # Find the owner of the closet
        if self.ownerId:
            self.ownerAv = None
            if self.ownerId in self.air.doId2do:
                self.ownerAv = self.air.doId2do[self.ownerId]
                self.__openCloset()
            else:
                self.air.dbInterface.queryObject(self.air.dbId, self.ownerId, self.__handleOwnerQuery,
                                             self.air.dclassesByName['DistributedToonAI'])
        else:
            self.notify.debug("this house has no owner, therefore we can't use the closet")
            # send a reset message to the client.  same as a completed purchase
            self.completePurchase(avId)

        
    def __openCloset(self):
        self.notify.debug("__openCloset")
        topList = list(self.ownerAv.getClothesTopsList())
        botList = list(self.ownerAv.getClothesBottomsList())
        self.ownerTops = tuple(topList)
        self.ownerBottoms = tuple(botList)
        
        self.sendUpdate("setState", [ClosetGlobals.OPEN,
                                     self.customerId, self.ownerAv.doId,
                                     self.ownerAv.dna.getGender(),
                                     topList, botList])

        # Start the timer
        taskMgr.doMethodLater(ClosetGlobals.TIMEOUT_TIME, 
                              self.sendTimeoutMovie,
                              self.uniqueName('clearMovie'))

    def removeItem(self, trashBlob, which):
        avId = self.air.getAvatarIdFromSender()
        if avId != self.customerId or avId != self.ownerId:
            return
        trashedDNA = ToonDNA.ToonDNA()
       
        # AI side verify trashBlob
        if not trashedDNA.isValidNetString(trashBlob):
            self.air.writeServerEvent('suspicious', avId, 'DistributedClosetAI.removeItem: invalid dna: %s' % trashBlob)
            return

        trashedDNA.makeFromNetString(trashBlob)
        # make a list of things to be deleted later, when user is "finished"
        if which & ClosetGlobals.SHIRT:
            self.deletedTops.append([trashedDNA.topTex, trashedDNA.topTexColor,
                                     trashedDNA.sleeveTex, trashedDNA.sleeveTexColor])
        if which & ClosetGlobals.SHORTS:
            self.deletedBottoms.append([trashedDNA.botTex, trashedDNA.botTexColor])

    def __finalizeDelete(self, avId):
        av = self.air.doId2do[avId]
        for top in self.deletedTops:
            av.removeItemInClothesTopsList(top[0], top[1], top[2], top[3])
        for bot in self.deletedBottoms:
            av.removeItemInClothesBottomsList(bot[0], bot[1])
        # empty the delete lists
        self.deletedTops = []
        self.deletedBottoms = []
        av.b_setClothesTopsList(av.getClothesTopsList())
        av.b_setClothesBottomsList(av.getClothesBottomsList())

    def updateToonClothes(self, av, blob):
        # This is what the client has told us the new DNA should be
        proposedDNA = ToonDNA.ToonDNA()
        proposedDNA.makeFromNetString(blob)

        # Don't completely trust the client.  Enforce that only the clothes
        # change here.  This eliminates the possibility of the gender, species, etc
        # of the toon changing, or a bug being exploited.
        updatedDNA = ToonDNA.ToonDNA()
        updatedDNA.makeFromNetString(self.customerDNA.makeNetString())
        updatedDNA.topTex = proposedDNA.topTex
        updatedDNA.topTexColor = proposedDNA.topTexColor
        updatedDNA.sleeveTex = proposedDNA.sleeveTex
        updatedDNA.sleeveTexColor = proposedDNA.sleeveTexColor
        updatedDNA.botTex = proposedDNA.botTex
        updatedDNA.botTexColor = proposedDNA.botTexColor
        updatedDNA.torso = proposedDNA.torso
        # [CUSTOM - anywhere]: derive girl skirt/shorts torso cut from the chosen bottom, not client torso
        if updatedDNA.gender == 'f' and len(updatedDNA.torso) == 2 and updatedDNA.botTex < len(ToonDNA.GirlBottoms):
            cut = ToonDNA.GirlBottoms[updatedDNA.botTex][1]
            updatedDNA.torso = updatedDNA.torso[0] + ('d' if cut == ToonDNA.SKIRT else 's')

        av.b_setDNAString(updatedDNA.makeNetString())
        return updatedDNA

    def _canPreviewHolidayClothes(self, av, blob):
        # [CUSTOM - anywhere]: require holiday clothing items to exist in inventory before broadcasting preview
        try:
            new = ToonDNA.ToonDNA(blob)
            top = (new.topTex, new.topTexColor, new.sleeveTex, new.sleeveTexColor)
            bottom = (new.botTex, new.botTexColor)
        except (AssertionError, IndexError, AttributeError, ValueError):
            return False

        holidayTop = self._hasHolidayTop(new)
        if holidayTop:
            equipped = (av.dna.topTex, av.dna.topTexColor, av.dna.sleeveTex, av.dna.sleeveTexColor)
            tops = self.ownerTops
            if top != equipped and not any(tuple(tops[i:i + 4]) == top for i in range(0, len(tops), 4)):
                return False
        holidayBottom = self._hasHolidayBottom(new)
        if holidayBottom:
            equipped = (av.dna.botTex, av.dna.botTexColor)
            ownerGender = self.ownerAv.dna.gender if self.ownerAv else getattr(self, 'gender', new.gender)
            bottoms = self.ownerBottoms if ownerGender == new.gender else ()
            if ((av.dna.gender != new.gender or bottom != equipped)
                    and not any(tuple(bottoms[i:i + 2]) == bottom for i in range(0, len(bottoms), 2))):
                return False
        self.holidayPreview = (self.holidayPreview or holidayTop or holidayBottom
                               or self._hasHolidayTop(av.dna) or self._hasHolidayBottom(av.dna))
        return True

    @staticmethod
    def _hasHolidayTop(dna):
        return (dna.topTex in (ToonDNA.MERRY_BRIGHT_SHIRT, ToonDNA.SANTA_SHIRT,
                               ToonDNA.SNOWMAN_SHIRT, ToonDNA.SNOWFLAKE_SHIRT)
                or dna.sleeveTex in (ToonDNA.MERRY_BRIGHT_SLEEVES, ToonDNA.SANTA_SLEEVES,
                                     ToonDNA.SNOWMAN_SLEEVES, ToonDNA.SNOWFLAKE_SLEEVES))

    @staticmethod
    def _hasHolidayBottom(dna):
        if dna.gender == 'm':
            return dna.botTex in (ToonDNA.MERRY_BRIGHT_BOY_SHORTS, ToonDNA.SANTA_BOY_SHORTS,
                                  ToonDNA.SNOWMAN_BOY_SHORTS, ToonDNA.SNOWFLAKE_BOY_SHORTS)
        return dna.botTex in (ToonDNA.MERRY_BRIGHT_GIRL_SHORTS, ToonDNA.MERRY_BRIGHT_SKIRT,
                              ToonDNA.SANTA_GIRL_SHORTS, ToonDNA.SANTA_SKIRT,
                              ToonDNA.SNOWMAN_GIRL_SHORTS, ToonDNA.SNOWMAN_SKIRT,
                              ToonDNA.SNOWFLAKE_GIRL_SHORTS, ToonDNA.SNOWFLAKE_SKIRT)
        
    def setDNA(self, blob, finished, which):
        assert(self.notify.debug('setDNA(): %s, finished=%s' % (self.timedOut, finished)))
        avId = self.air.getAvatarIdFromSender()
        if avId != self.customerId:
            if self.customerId:
                self.air.writeServerEvent('suspicious', avId, 'DistributedClosetAI.setDNA current customer %s' % (self.customerId))
                self.notify.warning("customerId: %s, but got setDNA for: %s" % (self.customerId, avId))
            return
        if (avId in self.air.doId2do):
            av = self.air.doId2do[avId]

            # make sure the DNA is valid
            testDNA = ToonDNA.ToonDNA()
            if not testDNA.isValidNetString(blob):
                self.air.writeServerEvent('suspicious', avId, 'DistributedClosetAI.setDNA: invalid dna: %s' % blob)
                return
            
            if (finished == 2 and avId == self.ownerId):
                # Set the DNA string now, since we haven't done it yet
                newDNA = self.updateToonClothes(av, blob)

                # SDN:  only add clothes if they have been changed (i.e. if (which & n) == 1)
                if which & ClosetGlobals.SHIRT:
                    self.notify.debug ("changing to shirt(%s,%s,%s,%s) and putting old shirt(%s,%s,%s,%s) in closet" % (newDNA.topTex,
                                                                                                                        newDNA.topTexColor,
                                                                                                                        newDNA.sleeveTex,
                                                                                                                        newDNA.sleeveTexColor,
                                                                                                                        self.customerDNA.topTex,
                                                                                                                        self.customerDNA.topTexColor, 
                                                                                                                        self.customerDNA.sleeveTex, 
                                                                                                                        self.customerDNA.sleeveTexColor))
                    # replace newDNA in closet with customerDNA (since we are now wearing newDNA)
                    if av.replaceItemInClothesTopsList(newDNA.topTex,
                                                       newDNA.topTexColor,
                                                       newDNA.sleeveTex,
                                                       newDNA.sleeveTexColor,
                                                       self.customerDNA.topTex,
                                                       self.customerDNA.topTexColor, 
                                                       self.customerDNA.sleeveTex, 
                                                       self.customerDNA.sleeveTexColor) == 1:
                        av.b_setClothesTopsList(av.getClothesTopsList())
                    else:
                        self.notify.warning('Closet: setDNA() - unable to save old tops - we exceeded the tops list length')
                if which & ClosetGlobals.SHORTS:
                    self.notify.debug("changing to bottom(%s,%s) and putting old bottom (%s,%s) in closet" % (newDNA.botTex,
                                                                                                              newDNA.botTexColor,
                                                                                                              self.customerDNA.botTex,
                                                                                                              self.customerDNA.botTexColor))
                    if av.replaceItemInClothesBottomsList(newDNA.botTex,
                                                          newDNA.botTexColor,
                                                          self.customerDNA.botTex,
                                                          self.customerDNA.botTexColor) == 1:
                        self.notify.debug("changing shorts and putting old shorts in closet")
                        av.b_setClothesBottomsList(av.getClothesBottomsList())
                    else:
                        self.notify.warning('Closet: setDNA() - unable to save old bottoms - we exceeded the bottoms list length')

                # remove any queued deleted items now
                self.__finalizeDelete(avId)

            elif (finished == 1):
                # Purchase cancelled - make sure DNA gets reset, but don't
                # burn the clothing ticket
                if self.customerDNA:
                    av.b_setDNAString(self.customerDNA.makeNetString())
                    # empty the delete lists
                    self.deletedTops = []
                    self.deletedBottoms = []

                    # tell the client to reset it's lists..
                    # on second thought, we don't need to do this, since we
                    # are exiting the closet.  the lists will be reset automatically
                    # on re-enter
                    # self.sendUpdate("resetItemLists")
                
            else:
                if self._canPreviewHolidayClothes(av, blob):
                    self.sendUpdate("setCustomerDNA", [avId, blob])
        else:
            self.notify.warning('no av for avId: %d' % avId)
        if (self.timedOut == 1 or finished == 0 or finished == 4):
            return
        if (self.busy == avId):
            self.notify.debug("sending complete purchase movie")
            taskMgr.remove(self.uniqueName('clearMovie'))
            self.completePurchase(avId)
        else:
            self.air.writeServerEvent('suspicious', avId, 'DistributedCloset.setDNA busy with %s' % (self.busy))
            self.notify.warning('setDNA from unknown avId: %s busy: %s' % (avId, self.busy))

    def __handleUnexpectedExit(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' has exited unexpectedly')

        # Only do customer work with the busy id
        if (self.customerId == avId):
            taskMgr.remove(self.uniqueName('clearMovie'))
            toon = self.air.doId2do.get(avId)
            if toon is not None and self.customerDNA:
                toon.b_setDNAString(self.customerDNA.makeNetString())
        else:
            self.notify.warning('invalid customer avId: %s, customerId: %s ' % (avId, self.customerId))

        # Only do busy work with the busy id
        # Warning: send the clear movie at the end of this transaction because
        # it clears out all the useful values needed here
        if (self.busy == avId):
            self.sendClearMovie(None)
        else:
            self.notify.warning('not busy with avId: %s, busy: %s ' % (avId, self.busy))

    def __handleBootMessage(self, avId):
        self.notify.warning('avatar:' + str(avId) + ' got booted ')
        # Only do customer work with the busy id
        if (self.customerId == avId):
            if self.customerDNA:
                toon = self.air.doId2do.get(avId)
                if toon:
                    toon.b_setDNAString(self.customerDNA.makeNetString())
        self.sendClearMovie(None)
        
        
    def completePurchase(self, avId):
        assert(self.notify.debug('completePurchase()'))
        self.busy = avId
        # Send a movie to reward the avatar
        self.sendUpdate("setMovie", [ClosetGlobals.CLOSET_MOVIE_COMPLETE,
                        avId,
                        ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(None)
        return

    def sendTimeoutMovie(self, task):
        assert(self.notify.debug('sendTimeoutMovie()'))
        # The timeout has expired.  Restore the client back to his
        # original DNA automatically (instead of waiting for the
        # client to request this).
        
        toon = self.air.doId2do.get(self.customerId)
        # On second thought, we're better off not asserting this.
        if (toon != None and self.customerDNA):
            toon.b_setDNAString(self.customerDNA.makeNetString())
            # Hmm, suppose the toon has logged out at the same time?
            # Is it possible to miss this update due to a race
            # condition?

        self.timedOut = 1
        self.sendUpdate("setMovie", [ClosetGlobals.CLOSET_MOVIE_TIMEOUT,
                                     self.busy,
                                     ClockDelta.globalClockDelta.getRealNetworkTime()])
        
        self.sendClearMovie(None)
        return Task.done


    def sendClearMovie(self, task):
        assert(self.notify.debug('sendClearMovie()'))
        # Ignore unexpected exits on whoever I was busy with
        prevCustomerId = self.customerId
        prevHoliday = self.holidayPreview
        self.ignoreAll()
        self.customerDNA = None
        self.customerId = None
        self.holidayPreview = False
        self.busy = 0
        self.timedOut = 0
        self.sendUpdate("setMovie", [ClosetGlobals.CLOSET_MOVIE_CLEAR,
                                     0,
                                     ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendUpdate("setState", [0, 0, 0, '', [], []])
        if prevHoliday and prevCustomerId:
            av = self.air.doId2do.get(prevCustomerId)
            if av:
                self.sendUpdate("setCustomerDNA", [prevCustomerId, av.dna.makeNetString()])
            else:
                self.sendUpdate("setCustomerDNA", [0, b''])
        else:
            self.sendUpdate("setCustomerDNA", [0, b''])

        self.ownerAv = None
        return Task.done

    def isClosetOwner(self):
        return self.ownerId == self.customerId

    def getOwnerId(self):
        return self.ownerId

    
    if __debug__:
        def debugPrint(self, message):
            """for debugging"""
            return self.notify.debug(
                    str(self.__dict__.get('block', '?'))+' '+message)

    def __handleOwnerQuery(self, dclass, fields):
        if not self.customerId:
            return
        if not fields:
            self.completePurchase(self.customerId)
            return
        self.topList = list(fields.get('setClothesTopsList', ([],))[0])
        self.bottomList = list(fields.get('setClothesBottomsList', ([],))[0])
        self.ownerTops = tuple(self.topList)
        self.ownerBottoms = tuple(self.bottomList)
        dnaBlob = fields.get('setDNAString', (b'',))[0]
        if dnaBlob:
            style = ToonDNA.ToonDNA()
            style.makeFromNetString(dnaBlob)
            self.gender = style.gender
        else:
            self.gender = 'm'

        self.sendUpdate("setState", [ClosetGlobals.OPEN, self.customerId, self.ownerId, self.gender, self.topList, self.bottomList])

        taskMgr.doMethodLater(ClosetGlobals.TIMEOUT_TIME, self.sendTimeoutMovie,
                              self.uniqueName('clearMovie'))