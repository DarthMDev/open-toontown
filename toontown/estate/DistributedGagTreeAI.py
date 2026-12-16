from toontown.estate import DistributedPlantBaseAI
from direct.directnotify import DirectNotifyGlobal
from . import GardenGlobals

class DistributedGagTreeAI(DistributedPlantBaseAI.DistributedPlantBaseAI):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedGagTreeAI')
    
    def __init__(self, typeIndex = 0, waterLevel = 0, growthLevel = 0, optional = False, ownerIndex = 0, plot = 0):
        DistributedPlantBaseAI.DistributedPlantBaseAI.__init__(self, typeIndex, waterLevel, growthLevel, optional, ownerIndex, plot)

        track, level = GardenGlobals.getTreeTrackAndLevel(typeIndex)
        self.gagTrack = track
        self.gagLevel = level

        self.maxFruit = GardenGlobals.PlantAttributes[typeIndex]['maxFruit']

    def hasFruit(self):
        return self.growthLevel >= self.growthThresholds[2]

    def doEpoch(self, numEpochs):
        growthLevel = self.getGrowthLevel()
        waterLevel = self.getWaterLevel()
        for i in range(numEpochs):
            waterLevel = self.getWaterLevel()
            growthLevel = self.getGrowthLevel()

            if waterLevel > 0:
                #print "growing plant"
                # grow the plant if it's not wilted
                if self.isWilted():
                    self.b_setWilted(False)
                else:
                    growthLevel += 1
                waterLevel -= 1
            else:
                waterLevel -= 1
                waterLevel = max (waterLevel, self.minWaterLevel)

            if waterLevel == self.minWaterLevel and not self.isWilted():
                # the toon let us die!
                self.b_setWilted(True)
                growthLevel = self.getWiltedLevel(growthLevel)

            self.b_setWaterLevel(waterLevel, False)

            # if we have duplicate gag trees, only 1 of it should bear fruit
            estate = simbase.air.doId2do.get(self.estateId)
            if estate:
                lowestPlotIndex = estate.findLowestGagTreePlot(self.ownerIndex, self.gagTrack,
                                                               self.gagLevel)
                if lowestPlotIndex != self.plot:
                    # aha we are a duplicate tree, force us not to fruit
                    if growthLevel >= self.growthThresholds[2]:                        
                        growthLevel = self.growthThresholds[2] -1
            self.b_setGrowthLevel(growthLevel, False)

        return (growthLevel, waterLevel)

    def _applyInstantGrowth(self):
        # [CUSTOM - anywhere]: un-wilt and grow tree to max allowed growth immediately when garden-instant-growth=1
        if self.isWilted():
            self.b_setWilted(False)
        top = self.growthThresholds[2]
        estate = simbase.air.doId2do.get(self.estateId)
        if estate:
            lowestPlotIndex = estate.findLowestGagTreePlot(self.ownerIndex, self.gagTrack, self.gagLevel)
            if lowestPlotIndex != self.plot:
                top = self.growthThresholds[2] - 1
        if self.getGrowthLevel() < top:
            self.b_setGrowthLevel(top)
        else:
            # Ensure client redraws if tree just un-wilted
            self.d_setGrowthLevel(self.getGrowthLevel())
        if estate:
            estate.updateToonBonusLevels(self.ownerIndex)

    def doFastGrowthTick(self, steps, decayWater, finalize=True):
        # [CUSTOM - anywhere]: fast periodic growth tick with wilt recovery, duplicate-tree cap, and organic updates
        changed = False
        top = self.growthThresholds[2]
        waterLevel = self.getWaterLevel()
        growthLevel = self.getGrowthLevel()
        estate = simbase.air.doId2do.get(self.estateId)

        if waterLevel > 0:
            if self.isWilted():
                self.b_setWilted(False, finalize)
                self.d_setGrowthLevel(growthLevel)
                changed = True
            elif growthLevel < top:
                newGrowth = min(top, growthLevel + steps)
                if estate:
                    lowestPlotIndex = estate.findLowestGagTreePlot(self.ownerIndex, self.gagTrack, self.gagLevel)
                    if lowestPlotIndex != self.plot and newGrowth >= top:
                        newGrowth = top - 1
                if newGrowth != growthLevel:
                    self.b_setGrowthLevel(newGrowth, finalize)
                    changed = True

        if decayWater:
            newWater = max(self.minWaterLevel, waterLevel - 1)
            if newWater != waterLevel:
                self.b_setWaterLevel(newWater, finalize)
                changed = True
            if newWater == self.minWaterLevel and not self.isWilted():
                self.b_setWilted(True, finalize)
                adjusted = self.getWiltedLevel(self.getGrowthLevel())
                if adjusted != self.getGrowthLevel():
                    self.b_setGrowthLevel(adjusted, finalize)
                else:
                    self.d_setGrowthLevel(adjusted)
                changed = True

        return changed

    # use this to find the adjusted growth level when a tree wilts
    def getWiltedLevel(self, growthLevel):
        if self.isFruiting():
            growthLevel = self.growthThresholds[2]-1

        return growthLevel
        
    def getWilted(self):
        return self.optional
    
    def setWilted(self, wilted, finalize):
        self.optional = wilted
        self.updateEstate(variety=wilted, finalize=finalize)

    def d_setWilted(self, wilted):
        self.sendUpdate('setWilted', [wilted])

    def b_setWilted(self, wilted, finalize=True):
        self.setWilted(wilted, finalize)
        self.d_setWilted(wilted)

    def isWilted(self):
        return self.getWilted()

    def requestHarvest(self):
        senderId = self.air.getAvatarIdFromSender()
        toon = simbase.air.doId2do.get(senderId)
        if not toon:
            self.sendInteractionDenied(senderId)
            return

        zoneId = self.zoneId
        estateOwnerDoId = simbase.air.estateMgr.zone2owner.get(zoneId)
        if not senderId == estateOwnerDoId:
            self.notify.warning("how did this happen, harvesting a flower you don't own")
            self.sendInteractionDenied(senderId)            
            return
        
        if not self.isFruiting() or self.isWilted():
            self.notify.warning("how did this happen, this tree isn't fruiting")
            self.sendInteractionDenied(senderId)            
            return


        if not self.requestInteractingToon(senderId):
            self.sendInteractionDenied(senderId)
            return        

        # add the fruit to the toon's inventory
        for i in range(self.maxFruit):
            toon.inventory.addItem(self.gagTrack, self.gagLevel)

        toon.d_setInventory(toon.inventory.makeNetString())

        # set the tree back to 'full grown' state... 
        growthLevel = self.growthThresholds[2] - 1
        self.b_setGrowthLevel(growthLevel)
        estate = simbase.air.doId2do.get(self.estateId)
        if estate:
            estate.updateToonBonusLevels(self.ownerIndex)

        # tell the toon to display a movie
        self.setMovie(GardenGlobals.MOVIE_HARVEST, senderId)

        #log that he's harvesting gags
        self.air.writeServerEvent("garden_gag_harvest", senderId, '%d|%d|%d' % (self.doId,self.gagTrack, self.gagLevel))
        
    def hasGagBonus(self):
        """
        gag trees give a bonus when they are 1 day away from fruiting, are not wilted.
        The check that you have the necessary lower level gag trees is done elsewhere
        """
        retval = (self.growthLevel >= self.growthThresholds[2] -1) and not self.isWilted()
        return retval
