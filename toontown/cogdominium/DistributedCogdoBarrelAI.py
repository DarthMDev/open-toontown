import random
from direct.directnotify import DirectNotifyGlobal
from direct.distributed import DistributedObjectAI
from toontown.cogdominium import CogdoBarrelRoomConsts

class DistributedCogdoBarrelAI(DistributedObjectAI.DistributedObjectAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedCogdoBarrelAI')

    def __init__(self, air, index, collectedCallback):
        DistributedObjectAI.DistributedObjectAI.__init__(self, air)
        self.grabbedBy = []
        self.index = index
        self.state = CogdoBarrelRoomConsts.StateHidden
        self.interactive = False
        self.collectedCallback = collectedCallback
        self.laff = random.randint(*CogdoBarrelRoomConsts.ToonUp)
        self.gagTrack = CogdoBarrelRoomConsts.BarrelProps[self.index].get('gagTrack', None)

    def isGagBarrel(self):
        return self.gagTrack is not None

    def generate(self):
        DistributedObjectAI.DistributedObjectAI.generate(self)

    def delete(self):
        DistributedObjectAI.DistributedObjectAI.delete(self)

    def getIndex(self):
        return self.index

    def getState(self):
        return self.state

    def d_setState(self, state):
        self.state = state
        self.sendUpdate('setState', [
            self.state])
        if self.state == CogdoBarrelRoomConsts.StateAvailable:
            self.grabbedBy = []

    def requestGrab(self):
        avId = self.air.getAvatarIdFromSender()
        av = self.air.doId2do.get(avId)
        if not av:
            self.notify.warning('requestGrab found no avatar with id %s' % avId)
            return

        if self.__canGrab(av):
            self.d_setGrab(avId)
        else:
            self.d_setReject()

    def __canRestockGags(self, av):
        if not av.hasTrackAccess(self.gagTrack):
            return False
        av.inventory.calcTotalProps()
        if av.inventory.totalProps >= av.getMaxCarry():
            return False
        maxLevel = min(CogdoBarrelRoomConsts.GagBarrelLevel, av.experience.getExpLevel(self.gagTrack))
        for level in range(maxLevel, -1, -1):
            if av.inventory.numItem(self.gagTrack, level) < av.inventory.getMax(self.gagTrack, level):
                return True
        return False

    def __canGrab(self, av):
        if self.state != CogdoBarrelRoomConsts.StateAvailable or not self.interactive or av.doId in self.grabbedBy:
            return False
        if self.isGagBarrel():
            return self.__canRestockGags(av)
        return not av.isToonedUp()

    def d_setGrab(self, avId):
        self.collectedCallback(self, avId)
        self.grabbedBy.append(avId)
        self.sendUpdate('setGrab', [
            avId])
        av = self.air.doId2do.get(avId)
        if av and self.isGagBarrel():
            track = self.gagTrack
            level = CogdoBarrelRoomConsts.GagBarrelLevel
            maxGags = av.getMaxCarry()
            av.inventory.calcTotalProps()
            numGags = av.inventory.totalProps
            numReward = min(CogdoBarrelRoomConsts.GagBarrelRewardPerGrab, maxGags - numGags)
            while numReward > 0 and level >= 0:
                result = av.inventory.addItem(track, level)
                if result <= 0:
                    level -= 1
                else:
                    numReward -= 1

            av.d_setInventory(av.inventory.makeNetString())
        elif av:
            av.toonUp(self.laff)

    def d_setReject(self):
        self.sendUpdate('setReject', [])

    def __str__(self):
        return 'Barrel %s' % self.index
