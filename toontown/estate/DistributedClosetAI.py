from direct.directnotify import DirectNotifyGlobal
from direct.distributed.ClockDelta import globalClockDelta
from toontown.estate.DistributedFurnitureItemAI import DistributedFurnitureItemAI
from toontown.estate import ClosetGlobals
from toontown.toon import ToonDNA


class DistributedClosetAI(DistributedFurnitureItemAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedClosetAI')

    def __init__(self, air, furnitureMgr, catalogItem):
        DistributedFurnitureItemAI.__init__(self, air, furnitureMgr, catalogItem)
        self.customerId = 0
        self.holidayPreview = False

    def getOwnerId(self):
        return self.furnitureMgr.house.ownerId

    def d_setMovie(self, mode, avId):
        self.sendUpdate('setMovie', [mode, avId, globalClockDelta.getRealNetworkTime(bits=16)])

    def _state(self, mode, av):
        tops = list(av.getClothesTopsList()) if av else []
        bots = list(av.getClothesBottomsList()) if av else []
        gender = av.dna.gender if av else 'm'
        self.sendUpdate('setState', [mode, self.customerId, self.getOwnerId(), gender, tops, bots])

    def enterAvatar(self):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None:
            return
        if self.customerId:
            self.sendUpdateToAvatarId(avId, 'freeAvatar', [])
            return
        self.customerId = avId
        self._state(ClosetGlobals.OPEN, av)
        taskMgr.doMethodLater(ClosetGlobals.TIMEOUT_TIME, self.__timeout, self.uniqueName('timeout'))
        self.acceptOnce(self.air.getAvatarExitEvent(avId), self.__handleUnexpectedExit, extraArgs=[avId])     # (idea from Toontown Infinite, see NOTICE.md)

    def __handleUnexpectedExit(self, avId):
        # the customer logged out or lost the connection: free the closet now, not after the 200 second timeout
        self.notify.warning('avatar %s left the closet unexpectedly' % avId)
        if self.customerId == avId:
            self._finish()
            self.d_setMovie(ClosetGlobals.CLOSET_MOVIE_CLEAR, 0)

    def __timeout(self, task):
        avId = self.customerId
        if avId:
            self.d_setMovie(ClosetGlobals.CLOSET_MOVIE_TIMEOUT, avId)
        self._finish()

    def _finish(self):
        taskMgr.remove(self.uniqueName('timeout'))
        if self.customerId:
            av = self.air.doId2do.get(self.customerId)
            if self.holidayPreview and av:
                self.sendUpdate('setCustomerDNA', [self.customerId, av.dna.makeNetString()])
            self.ignore(self.air.getAvatarExitEvent(self.customerId))
        self.holidayPreview = False
        self.customerId = 0
        self.sendUpdate('setState', [ClosetGlobals.CLOSED, 0, self.getOwnerId(), 'm', [], []])

    def delete(self):
        taskMgr.remove(self.uniqueName('timeout'))
        DistributedFurnitureItemAI.delete(self)

    def setDNA(self, blob, finished, which):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None or avId != self.customerId:
            return
        if finished == 0:                         # live preview for everyone watching
            if self._canPreviewHolidayClothes(av, blob):
                self.sendUpdate('setCustomerDNA', [avId, blob])
            return
        if finished == 2 and avId == self.getOwnerId():
            self.__commit(av, blob, which)
        self.d_setMovie(ClosetGlobals.CLOSET_MOVIE_COMPLETE, avId)
        self._finish()
        self.d_setMovie(ClosetGlobals.CLOSET_MOVIE_CLEAR, 0)

    def _canPreviewHolidayClothes(self, av, blob):
        try:
            new = ToonDNA.ToonDNA(blob)
            top = (new.topTex, new.topTexColor, new.sleeveTex, new.sleeveTexColor)
            bottom = (new.botTex, new.botTexColor)
        except (AssertionError, IndexError, AttributeError, ValueError):
            return False

        # The Closet UI permits guests to preview the owner's clothes. Keep
        # that behavior while requiring the holiday items to exist in inventory.
        owner = self.air.doId2do.get(self.getOwnerId())
        holidayTop = self._hasHolidayTop(new)
        if holidayTop:
            equipped = (av.dna.topTex, av.dna.topTexColor, av.dna.sleeveTex, av.dna.sleeveTexColor)
            tops = owner.getClothesTopsList() if owner else ()
            if top != equipped and not any(tuple(tops[i:i + 4]) == top for i in range(0, len(tops), 4)):
                return False
        holidayBottom = self._hasHolidayBottom(new)
        if holidayBottom:
            equipped = (av.dna.botTex, av.dna.botTexColor)
            bottoms = owner.getClothesBottomsList() if owner and owner.dna.gender == new.gender else ()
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

    def __commit(self, av, blob, which):
        new = ToonDNA.ToonDNA()
        new.makeFromNetString(blob)
        cur = av.dna
        if which & ClosetGlobals.SHIRT:
            want = (new.topTex, new.topTexColor, new.sleeveTex, new.sleeveTexColor)
            tops = list(av.getClothesTopsList())
            for i in range(0, len(tops), 4):
                if tuple(tops[i:i + 4]) == want:
                    tops[i:i + 4] = [cur.topTex, cur.topTexColor, cur.sleeveTex, cur.sleeveTexColor]
                    cur.topTex, cur.topTexColor, cur.sleeveTex, cur.sleeveTexColor = want
                    av.b_setClothesTopsList(tops)
                    break
        if which & ClosetGlobals.SHORTS:
            want = (new.botTex, new.botTexColor)
            bots = list(av.getClothesBottomsList())
            for i in range(0, len(bots), 2):
                if tuple(bots[i:i + 2]) == want:
                    bots[i:i + 2] = [cur.botTex, cur.botTexColor]
                    cur.botTex, cur.botTexColor = want
                    # Save the cut selected by the owned bottom, not the client's torso.
                    if cur.gender == 'f' and len(cur.torso) == 2 and cur.botTex < len(ToonDNA.GirlBottoms):
                        cut = ToonDNA.GirlBottoms[cur.botTex][1]
                        cur.torso = cur.torso[0] + ('d' if cut == ToonDNA.SKIRT else 's')
                    av.b_setClothesBottomsList(bots)
                    break
        av.b_setDNAString(cur.makeNetString())

    def removeItem(self, item, topOrBottom):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if av is None or avId != self.customerId or avId != self.getOwnerId():
            return
        item = list(item)
        if topOrBottom == 0:
            lst = list(av.getClothesTopsList())
            n = 4
        else:
            lst = list(av.getClothesBottomsList())
            n = 2
        for i in range(0, len(lst), n):
            if lst[i:i + n] == item:
                del lst[i:i + n]
                if topOrBottom == 0:
                    av.b_setClothesTopsList(lst)
                else:
                    av.b_setClothesBottomsList(lst)
                break
        self._state(ClosetGlobals.OPEN, av)
