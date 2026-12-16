import json
import os
import pickle
import time

from direct.directnotify import DirectNotifyGlobal
from direct.showbase.DirectObject import DirectObject

from . import HouseGlobals

# Every account has six avatar slots, so an estate has six house slots.
NUM_HOUSES = 6

# [CUSTOM - anywhere]: read-only legacy estate_data/ save directory for one-time migration into Astron DB
_LEGACY_SAVE_DIR = 'estate_data'


def _loadLegacyHouseBlobs(avId, notify=None):
    """[CUSTOM - anywhere]: read legacy estate_data/<avId>.pickle into Astron DistributedHouse DB fields, or return None."""
    if not avId:
        return None
    path = os.path.join(_LEGACY_SAVE_DIR, '%d.pickle' % avId)
    if not os.path.exists(path):
        return None
    try:
        from toontown.catalog import CatalogItem, CatalogItemList
        with open(path, 'rb') as f:
            saved = pickle.load(f)
        if not isinstance(saved, dict) or not saved:
            return None
        keyMap = (
            ('room', 'setInteriorItems', CatalogItem.Location | CatalogItem.Customization),
            ('attic', 'setAtticItems', CatalogItem.Customization),
            ('wallpaper', 'setAtticWallpaper', CatalogItem.Customization),
            ('surfaces', 'setInteriorWallpaper', CatalogItem.Customization),
            ('windows', 'setAtticWindows', CatalogItem.Customization),
            ('placedWindows', 'setInteriorWindows', CatalogItem.Customization | CatalogItem.WindowPlacement),
        )
        fields = {}
        hasData = False
        for legacyKey, dcField, store in keyMap:
            raw = saved.get(legacyKey, b'')
            if not isinstance(raw, bytes):
                return None
            if raw:
                items = CatalogItemList.CatalogItemList(raw, store=store)
                encoded = items.getBlob(store=store)
                fields[dcField] = (encoded,)
                if encoded:
                    hasData = True
            else:
                fields[dcField] = (b'',)
        return fields if hasData else None
    except Exception as exc:
        if notify:
            notify.warning('could not migrate legacy house file %s: %s' % (path, exc))
        return None


def _loadLegacyGardenItems(avId, notify=None):
    """[CUSTOM - anywhere]: read legacy estate_data/<avId>_garden.json into Anesidora lawnItem tuples, or return (None, None)."""
    if not avId:
        return (None, None)
    path = os.path.join(_LEGACY_SAVE_DIR, '%d_garden.json' % avId)
    if not os.path.exists(path):
        return (None, None)
    try:
        from . import GardenGlobals
        with open(path, 'r') as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            return (None, None)
        spots = raw.get('spots')
        if not isinstance(spots, dict):
            return (None, None)
        ts = max(0, int(raw.get('time', 0) or 0))
        items = []
        for spotKey, data in sorted(spots.items(), key=lambda kv: int(kv[0]) if str(kv[0]).lstrip('-').isdigit() else -1):
            if not isinstance(data, dict):
                continue
            try:
                plotIdx = int(spotKey)
            except (TypeError, ValueError):
                continue
            if not (0 <= plotIdx <= 255):
                continue
            kind = data.get('kind')
            if kind == 'flower':
                typeIdx = int(data.get('species', -1))
                water = int(data.get('water', 0))
                growth = int(data.get('growth', 0))
                optional = int(data.get('variety', 0))
            elif kind == 'tree':
                typeIdx = int(data.get('type', -1))
                water = int(data.get('water', 0))
                growth = int(data.get('growth', 0))
                optional = 1 if (data.get('wilted') or water < 0) else 0
            elif kind == 'statue':
                typeIdx = int(data.get('species', -1))
                water, growth, optional = 0, 0, 0
            elif kind == 'toonstatue':
                typeIdx = int(data.get('species', -1))
                water, growth = 0, 0
                optional = int(data.get('optional', 0))
            else:
                continue
            if typeIdx not in GardenGlobals.PlantAttributes or not (0 <= typeIdx <= 255):
                continue
            water = max(-128, min(127, water))
            growth = max(-128, min(127, growth))
            optional = max(0, min(65535, optional))
            items.append((typeIdx, plotIdx, water, growth, optional))
        return (items, ts)
    except Exception as exc:
        if notify:
            notify.warning('could not migrate legacy garden file %s: %s' % (path, exc))
        return (None, None)


def _loadLegacyRental(avIds, notify=None):
    """[CUSTOM - anywhere]: read active legacy estate_data/<avId>_rental.json, returning (rentalType, untilTimestamp)."""
    now = time.time()
    bestType, bestUntil = 0, 0
    for avId in avIds:
        if not avId:
            continue
        path = os.path.join(_LEGACY_SAVE_DIR, '%d_rental.json' % avId)
        if not os.path.exists(path):
            continue
        try:
            with open(path, 'r') as f:
                saved = json.load(f)
            if not isinstance(saved, dict):
                continue
            rType = int(saved.get('type', 0) or 0)
            until = int(saved.get('until', 0) or 0)
            if rType > 0 and until > now and until > bestUntil:
                bestType, bestUntil = rType, until
        except Exception as exc:
            if notify:
                notify.warning('could not read legacy rental file %s: %s' % (path, exc))
    return (bestType, bestUntil)


class LoadEstateOperation(DirectObject):
    """
    Loads (and if necessary creates) an estate, its houses and its pets.

    OTP used to do all of this with a single getEstate query that returned the
    estate, all of the houses and all of the pets in one packet. We don't have
    that on Astron, so we start from the account, find or make its estate, then
    its houses and pets, and activate each one into the estate zone as we go.

    When everything is up the manager's callback is run as
    callback(avId, ownerId, estate, houses). estate is None if the load failed.
    """

    notify = DirectNotifyGlobal.directNotify.newCategory('LoadEstateOperation')

    def __init__(self, mgr, callback):
        self.mgr = mgr
        self.air = mgr.air
        self.callback = callback

        self.avId = 0
        self.ownerId = 0
        self.zoneId = 0

        self.accountId = 0
        self.account = None
        self.avIds = [0] * NUM_HOUSES   # the account's ACCOUNT_AV_SET

        self.estateId = 0
        self.estate = None

        self.houses = [None] * NUM_HOUSES
        self.pendingHouses = set()
        # [CUSTOM - anywhere]: track (slotAvId, petId) pairs so PetManagerAI-managed online pets are not double-activated
        self.slotPets = []

        self.done = False

    def start(self, avId, ownerId, zoneId):
        self.avId = avId
        self.ownerId = ownerId
        self.zoneId = zoneId

        # We only ever build an estate for the owner going to his own estate,
        # so the message sender's account is the one that owns it.
        self.accountId = self.air.getAccountIdFromSender()
        if not self.accountId:
            self.__fail('no account on the message sender')
            return

        self.air.dbInterface.queryObject(self.air.dbId, self.accountId,
                                         self.__handleAccountRetrieved)

    def __handleAccountRetrieved(self, dclass, fields):
        if fields is None:
            self.__fail("account %s wasn't found in the database" % self.accountId)
            return

        self.account = fields

        # Grab the avatar set and pad it out to a full six slots.
        avIds = list(fields.get('ACCOUNT_AV_SET', []))[:NUM_HOUSES]
        avIds += [0] * (NUM_HOUSES - len(avIds))
        self.avIds = avIds

        self.estateId = fields.get('ESTATE_ID', 0)
        if self.estateId:
            existing = self.air.doId2do.get(self.estateId)
            if existing is not None:
                self.__handleEstateGenerated(existing)
            else:
                # Verify ESTATE_ID points to a valid DistributedEstate in the Astron DB before activating.
                self.air.dbInterface.queryObject(self.air.dbId, self.estateId,
                                                 self.__handleEstateChecked)
        else:
            # First time this account has visited an estate; make one.
            self.__createEstate()

    def __handleEstateChecked(self, dclass, fields):
        if dclass is None or dclass.getName() != 'DistributedEstate' or fields is None:
            self.notify.warning('ESTATE_ID %s on account %s is missing or invalid (%s); creating a new estate' %
                                (self.estateId, self.accountId, dclass.getName() if dclass else None))
            self.estateId = 0
            self.__createEstate()
            return
        self.__activateEstate()

    def __createEstate(self):
        # Fill in all of the estate's db fields. The ram fields (clouds, dawn
        # time, treasures and so on) get their dc defaults when we activate.
        latestEpoch = 0
        rentalType, rentalTimeStamp = _loadLegacyRental(self.avIds, self.notify)
        fields = {
            'setEstateType': (0,),
            'setLastEpochTimeStamp': (0,),
            'setRentalTimeStamp': (rentalTimeStamp,),
            'setRentalType': (rentalType,),
            'setDecorData': ([],),
        }
        for i in range(NUM_HOUSES):
            slotAvId = self.avIds[i]
            fields['setSlot%dToonId' % i] = (slotAvId,)
            # [CUSTOM - anywhere]: migrate legacy estate_data/<avId>_garden.json once when creating DB estate
            legacyItems, legacyTs = _loadLegacyGardenItems(slotAvId, self.notify)
            if legacyItems is not None:
                fields['setSlot%dItems' % i] = (legacyItems,)
                if legacyTs > latestEpoch:
                    latestEpoch = legacyTs
                self.notify.info('migrated legacy garden (%d items) for toon %s into slot %d' %
                                 (len(legacyItems), slotAvId, i))
            else:
                fields['setSlot%dItems' % i] = ([(255, 0, -1, -1, 0)],)
        if latestEpoch:
            fields['setLastEpochTimeStamp'] = (latestEpoch,)
        if rentalType and rentalTimeStamp:
            self.notify.info('migrated legacy estate rental (%s until %s)' % (rentalType, rentalTimeStamp))

        self.air.dbInterface.createObject(self.air.dbId,
                                         self.air.dclassesByName['DistributedEstateAI'],
                                         fields, self.__handleEstateCreated)

    def __handleEstateCreated(self, estateId):
        if not estateId:
            self.__fail('the database could not create an estate')
            return

        self.estateId = estateId

        # Remember the estate on the account so we find it next time.
        self.air.dbInterface.updateObject(self.air.dbId, self.accountId,
                                         self.air.dclassesByName['AstronAccountAI'],
                                         {'ESTATE_ID': estateId})

        self.__activateEstate()

    def __activateEstate(self):
        existing = self.air.doId2do.get(self.estateId)
        if existing is not None:
            self.__handleEstateGenerated(existing)
            return
        # Activating the row hands it to the DBSS, which generates a live
        # DistributedEstateAI for us in the estate zone and fires its
        # generate event.
        self.acceptOnce('generate-%d' % self.estateId, self.__handleEstateGenerated)
        self.air.sendActivate(self.estateId, self.air.districtId, self.zoneId)

    def __handleEstateGenerated(self, estate):
        self.estate = estate
        # The estate hangs its butterflies and pets off a single avId; use
        # the owner's.
        estate.avId = self.ownerId
        estate.startEstate()
        self.__loadHouses()

    def __loadHouses(self):
        self.pendingHouses = set(range(NUM_HOUSES))
        for i in range(NUM_HOUSES):
            avId = self.avIds[i]
            if not avId:
                # Empty slot. We still want a house standing there, but there's
                # no toon to own it, so make a throwaway one that isn't saved.
                self.__makeEmptyHouse(i)
                continue

            # One query gives us the toon's house, pet and name all at once.
            def gotToon(dclass, fields, i=i, avId=avId):
                self.__handleToonRetrieved(i, avId, dclass, fields)

            self.air.dbInterface.queryObject(self.air.dbId, avId, gotToon)

    def __handleToonRetrieved(self, index, avId, dclass, fields):
        if fields is None:
            self.notify.warning('toon %s (slot %s) is missing, making an empty house' %
                                (avId, index))
            self.__makeEmptyHouse(index)
            return

        houseId = fields.get('setHouseId', (0,))[0]
        petId = fields.get('setPetId', (0,))[0]
        name = fields.get('setName', ('',))[0]
        dnaString = fields.get('setDNAString', (b'',))[0]

        if petId:
            self.slotPets.append((avId, petId))

        if houseId:
            existing = self.air.doId2do.get(houseId)
            if existing is not None:
                self.__handleHouseGenerated(index, existing)
            else:
                # [CUSTOM - anywhere]: existing anywhere saves can have non-DB AI IDs (e.g. 401004855) in setHouseId;
                # verify the house row exists in Astron DB and recreate if missing instead of hanging.
                def checkedHouse(hdclass, hfields, index=index, avId=avId, houseId=houseId, name=name, dnaString=dnaString):
                    if hdclass is None or hdclass.getName() != 'DistributedHouse' or hfields is None:
                        self.notify.warning('setHouseId %s for toon %s is missing or invalid (%s); creating a new house' %
                                            (houseId, avId, hdclass.getName() if hdclass else None))
                        self.__createHouse(index, avId, name, dnaString=dnaString, linkToon=True)
                    else:
                        self.__activateHouse(index, houseId, avId)

                self.air.dbInterface.queryObject(self.air.dbId, houseId, checkedHouse)
        else:
            # This toon has never had a house, so build one and remember it.
            self.__createHouse(index, avId, name, dnaString=dnaString, linkToon=True)

    def __createHouse(self, index, ownerId, name, dnaString=b'', linkToon=False):
        from . import DistributedHouseAI
        # [CUSTOM - anywhere]: optionally color each house closest to its owner's toon color instead of slot index
        color = index
        if simbase.config.GetBool('want-toon-color-houses', True):
            av = self.air.doId2do.get(ownerId)
            if av is not None and hasattr(av, 'getDNAString'):
                dnaString = av.getDNAString()
            if dnaString:
                color = DistributedHouseAI.DistributedHouseAI.colorForToon(dnaString, fallback=index)

        # An empty interior (no wallpaper or windows) is the signal
        # setupEnvirons uses to lay down the starter furniture.
        fields = {
            'setHouseType': (HouseGlobals.HOUSE_DEFAULT,),
            'setGardenPos': (index,),
            'setAvatarId': (ownerId,),
            'setName': (name,),
            'setColor': (color,),
            'setAtticItems': (b'',),
            'setInteriorItems': (b'',),
            'setAtticWallpaper': (b'',),
            'setInteriorWallpaper': (b'',),
            'setAtticWindows': (b'',),
            'setInteriorWindows': (b'',),
            'setDeletedItems': (b'',),
        }
        # [CUSTOM - anywhere]: migrate legacy estate_data/<avId>.pickle house once when creating DB house
        legacyHouse = _loadLegacyHouseBlobs(ownerId, self.notify)
        if legacyHouse:
            fields.update(legacyHouse)
            self.notify.info('migrated legacy house layout for toon %s into slot %d' % (ownerId, index))

        def created(houseId, index=index, ownerId=ownerId, linkToon=linkToon):
            if not houseId:
                self.notify.warning('the database could not create a house for slot %s' % index)
                self.__houseFinished(index)
                return

            if linkToon and ownerId:
                self.air.dbInterface.updateObject(self.air.dbId, ownerId,
                                                 self.air.dclassesByName['DistributedToonAI'],
                                                 {'setHouseId': (houseId,)})
                av = self.air.doId2do.get(ownerId)
                if av:
                    av.b_setHouseId(houseId)

            self.__activateHouse(index, houseId, ownerId)

        self.air.dbInterface.createObject(self.air.dbId,
                                         self.air.dclassesByName['DistributedHouseAI'],
                                         fields, created)

    def __makeEmptyHouse(self, index):
        # A house for an empty slot. We generate it straight onto the state
        # server with no database object behind it, so it just goes away when
        # the estate unloads.
        from . import DistributedHouseAI

        house = DistributedHouseAI.DistributedHouseAI(self.air)
        house.setHousePos(index)
        house.setColor(index)
        house.setGardenPos(index)
        house.setHouseType(HouseGlobals.HOUSE_DEFAULT)
        house.setAvatarId(0)
        house.setName('')
        house.generateWithRequired(self.zoneId)
        self.__handleHouseGenerated(index, house)

    def __activateHouse(self, index, houseId, ownerId):
        existing = self.air.doId2do.get(houseId)
        if existing is not None:
            self.__handleHouseGenerated(index, existing)
            return
        # setHousePos isn't a db field, so the row doesn't know where it sits.
        # Pass the slot index along with the activation.
        def generated(house, index=index):
            self.__handleHouseGenerated(index, house)

        self.acceptOnce('generate-%d' % houseId, generated)
        self.air.sendActivate(houseId, self.air.districtId, self.zoneId,
                             self.air.dclassesByName['DistributedHouseAI'],
                             {'setHousePos': (index,)})

    def __handleHouseGenerated(self, index, house):
        house.estate = self.estate
        house.estateId = self.estate.doId
        self.houses[index] = house
        self.estate.houses[index] = house
        self.estate.houseList.append(house)
        if house.ownerId:
            house.checkOwner()

        self.__houseFinished(index)

    def __houseFinished(self, index):
        self.pendingHouses.discard(index)
        if not self.pendingHouses:
            self.__finish()

    def __finish(self):
        if self.done:
            return
        self.done = True

        # Tell the estate about the pets (it uses them for pet collisions).
        allPetIds = [petId for _, petId in self.slotPets]
        self.estate.setPetIds(allPetIds)
        # [CUSTOM - anywhere]: online toons' doodles are managed by PetManagerAI; only activate
        # offline account alt toons' pets here when want-estate-alt-pets is enabled, and track them
        # for cleanup on estate unload.
        if simbase.config.GetBool('want-estate-alt-pets', True):
            for slotAvId, petId in self.slotPets:
                if slotAvId != self.ownerId and slotAvId not in self.air.doId2do and petId not in self.air.doId2do:
                    self.air.sendActivate(petId, self.air.districtId, self.zoneId)
                    self.estate.activatedPetIds.append(petId)

        # Now that the houses exist, start the rentals and the gardens.
        self.estate.postHouseInit()
        avIdList = [house.ownerId if house else 0 for house in self.houses]
        self.estate.gardenInit(avIdList)

        self.ignoreAll()
        self.callback(self.avId, self.ownerId, self.estate, self.houses)

    def __fail(self, message):
        self.notify.warning(message)
        self.ignoreAll()
        if not self.done:
            self.done = True
            self.callback(self.avId, self.ownerId, None, self.houses)
