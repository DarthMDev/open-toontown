"""Live 3D reward previews for the Shticker Book Holiday Events panel."""

import builtins

from direct.directnotify import DirectNotifyGlobal
from direct.interval.IntervalGlobal import LerpHprInterval
from direct.task.Task import Task
from panda3d.core import ClockObject, VBase3
from toontown.ai.HollyJollyGlobals import CARDS, COSTUME_LOOKS
from toontown.pets import HolidayDoodleAppearance, Pet, PetDNA
from toontown.toon import HolidayCosmetics, NPCToons, Toon, ToonDNA


notify = DirectNotifyGlobal.directNotify.newCategory('HolidayRewardPreview')

CARD_BY_IMAGE = {image: (kind, symbol) for _, image, kind, symbol in CARDS.values()}

_clock = ClockObject.getGlobalClock()
_FALLBACK_NPC_ID = 2001  # Flippy


def _getLocalToonStyle():
    baseObj = getattr(builtins, 'base', None)
    localAv = getattr(baseObj, 'localAvatar', None) if baseObj is not None else None
    style = getattr(localAv, 'style', None)
    if style is not None and hasattr(style, 'makeNetString'):
        return style
    return None


def buildOutfitDNA(symbol, baseStyle=None):
    """Build a cloned ToonDNA wearing the specified Holly Jolly outfit."""
    dna = ToonDNA.ToonDNA()
    sourceStyle = baseStyle if baseStyle is not None and hasattr(baseStyle, 'makeNetString') else _getLocalToonStyle()
    if sourceStyle is not None:
        dna.makeFromNetString(sourceStyle.makeNetString())
    else:
        dna.newToonFromProperties(*NPCToons.NPCToonDict[_FALLBACK_NPC_ID][2])

    dna.topTex = getattr(ToonDNA, f'{symbol}_SHIRT')
    dna.sleeveTex = getattr(ToonDNA, f'{symbol}_SLEEVES')
    if dna.getGender() == 'm':
        dna.botTex = getattr(ToonDNA, f'{symbol}_BOY_SHORTS')
    elif len(dna.torso) >= 2 and dna.torso[1] == 'd':
        dna.botTex = getattr(ToonDNA, f'{symbol}_SKIRT')
    else:
        dna.botTex = getattr(ToonDNA, f'{symbol}_GIRL_SHORTS')

    dna.topTexColor = ToonDNA.MERRY_BRIGHT_TINT
    dna.sleeveTexColor = ToonDNA.MERRY_BRIGHT_TINT
    dna.botTexColor = ToonDNA.MERRY_BRIGHT_TINT
    return dna


class RewardPreview3D:
    """Owns one 3D GUI reward preview (actor/prop, turntable, and animations)."""

    _serial = 0

    def __init__(self, anchor, spinInterval=None, actor=None, pet=None, propUpdate=None,
                 staticAnim=None, spin=False):
        RewardPreview3D._serial += 1
        self.anchor = anchor
        self.spinInterval = spinInterval
        self.actor = actor
        self.pet = pet
        self.propUpdate = propUpdate
        self.staticAnim = staticAnim
        self.spin = spin
        self.task = None
        self.taskName = f'holiday-reward-preview-{RewardPreview3D._serial}'
        self._animStart = _clock.getFrameTime()
        self._paused = False
        self._destroyed = False

        if self.propUpdate is not None:
            self.propUpdate(0)
            self._startPropTask()
        if self.spinInterval is not None:
            self.spinInterval.loop()

    @classmethod
    def create(cls, parent, imageKey, pos, boxWidth, boxHeight, spin=False, yDepth=None):
        """Create a 3D preview attached to ``parent``, or return None to use PNG fallback."""
        entry = CARD_BY_IMAGE.get(imageKey)
        if entry is None:
            return None
        kind, symbol = entry
        y = yDepth if yDepth is not None else (-1.0 if spin else -0.5)
        z = pos[2] if len(pos) > 2 else pos[1]
        anchor = parent.attachNewNode(f'holiday-preview-{imageKey}')
        anchor.setPos(pos[0], y, z)
        anchor.setDepthTest(True)
        anchor.setDepthWrite(True)

        try:
            if kind == 'outfit':
                preview = cls._buildOutfit(anchor, symbol, boxWidth, boxHeight, spin)
            elif kind in ('hat', 'backpack'):
                preview = cls._buildProp(anchor, kind, symbol, boxWidth, boxHeight, spin)
            elif kind == 'costume':
                preview = cls._buildCostume(anchor, symbol, boxWidth, boxHeight, spin)
            else:
                preview = None
        except Exception as error:
            notify.warning('Failed to build 3D preview for %s: %s' % (imageKey, error))
            preview = None

        if preview is None:
            anchor.removeNode()
        return preview

    @staticmethod
    def _frameTarget(anchor, target, boxWidth, boxHeight, spin, pitchDeg=0,
                     startH=160, spinDuration=9.0, measureNode=None):
        pitchNode = anchor.attachNewNode('pitch')
        if pitchDeg:
            pitchNode.setP(pitchDeg)
        rotateNode = pitchNode.attachNewNode('rotate')
        rotateNode.setH(180 if spin else startH)
        scaleNode = rotateNode.attachNewNode('scale')
        target.reparentTo(scaleNode)

        bounds = (measureNode or target).getTightBounds(scaleNode)
        if not bounds or len(bounds) < 2:
            return None
        low, high = bounds
        extents = high - low
        maxSpanX = max(extents.x, extents.y, 0.001)
        maxSpanZ = max(extents.z, 0.001)
        fitScale = min(boxWidth / maxSpanX, boxHeight / maxSpanZ)
        scaleNode.setScale(fitScale)
        center = (low + high) * 0.5
        target.setPos(-center.x, -center.y, -center.z)

        if spin:
            return LerpHprInterval(
                rotateNode, spinDuration, VBase3(540, 0, 0), startHpr=VBase3(180, 0, 0)
            )
        return None

    @classmethod
    def _buildOutfit(cls, anchor, symbol, boxWidth, boxHeight, spin):
        shirtIdx = getattr(ToonDNA, f'{symbol}_SHIRT')
        if loader.loadTexture(ToonDNA.Shirts[shirtIdx], okMissing=True) is None:
            return None

        dna = buildOutfitDNA(symbol)
        actor = Toon.Toon()
        try:
            actor.setPickable(0)
            actor.setDNA(dna)
            if actor.hasLOD():
                actor.useLOD(1000)
            actor.hideName()
            actor.hideNametag3d()
            if getattr(actor, 'dropShadow', None) is not None and not actor.dropShadow.isEmpty():
                actor.dropShadow.hide()
            geomNode = actor.getGeomNode()
            geomNode.setDepthTest(1)
            geomNode.setDepthWrite(1)

            actor.pose('neutral', 0)
            actor.update(force=True)
            spinInterval = cls._frameTarget(
                anchor, actor, boxWidth, boxHeight, spin,
                startH=160, spinDuration=9.0, measureNode=geomNode,
            )
            if spin:
                actor.loop('neutral')
                actor.startBlink()
        except Exception:
            actor.delete()
            raise

        return cls(anchor, spinInterval=spinInterval, actor=actor, staticAnim='neutral', spin=spin)

    @classmethod
    def _buildProp(cls, anchor, kind, symbol, boxWidth, boxHeight, spin):
        idx = getattr(ToonDNA, symbol)
        modelPath = ToonDNA.HatModels[idx] if kind == 'hat' else ToonDNA.BackpackModels[idx]
        model = loader.loadModel(modelPath, okMissing=True)
        if model is None or model.isEmpty():
            return None

        model.setDepthTest(True)
        model.setDepthWrite(True)
        propUpdate = None
        if kind == 'hat' and idx == ToonDNA.REINDEER_ANTLERS:
            propUpdate = HolidayCosmetics.antlerAnimation(model)
        elif kind == 'backpack':
            if idx == ToonDNA.WINTER_GLOBE:
                propUpdate = HolidayCosmetics.globeAnimation(model)
            elif idx == ToonDNA.CHRISTMAS_SURPRISE:
                propUpdate = HolidayCosmetics.surpriseAnimation(model)

        startH = 205 if kind == 'backpack' else 155
        spinInterval = cls._frameTarget(
            anchor, model, boxWidth * 0.92, boxHeight * 0.92, spin,
            pitchDeg=15, startH=startH, spinDuration=8.5,
        )
        return cls(anchor, spinInterval=spinInterval, propUpdate=propUpdate, spin=spin)

    @classmethod
    def _buildCostume(cls, anchor, symbol, boxWidth, boxHeight, spin):
        look = COSTUME_LOOKS.get(symbol)
        if not look:
            return None
        if loader.loadTexture(HolidayDoodleAppearance.TEXTURES + look + '-body.png', okMissing=True) is None:
            return None
        pet = Pet.Pet(forGui=1)
        try:
            pet.setPickable(0)
            pet.setDNA([0] * PetDNA.NumFields)
            if getattr(pet, 'dropShadow', None) is not None and not pet.dropShadow.isEmpty():
                pet.dropShadow.hide()
            pet.hideName()
            pet.hideNametag3d()
            pet.setHolidayAppearance(symbol)
            appearance = getattr(pet, 'holidayAppearance', None)
            if appearance is None or appearance.look != look:
                pet.delete()
                return None

            geomNode = pet.getGeomNode()
            geomNode.setDepthTest(1)
            geomNode.setDepthWrite(1)
            pet.pose('neutralHappy', 0)
            pet.update(force=True)
            spinInterval = cls._frameTarget(
                anchor, pet, boxWidth, boxHeight, spin,
                startH=155, spinDuration=9.0, measureNode=geomNode,
            )
            if spin:
                pet.loop('neutralHappy')
        except Exception:
            if hasattr(pet, 'eyes'):
                pet.delete()
            else:
                pet.removeNode()
            raise

        return cls(anchor, spinInterval=spinInterval, pet=pet, staticAnim='neutralHappy', spin=spin)

    def _startPropTask(self):
        if self.propUpdate is None or self.task is not None or self._paused or self._destroyed:
            return
        self._animStart = _clock.getFrameTime()
        self.task = taskMgr.add(self._tickProp, self.taskName)

    def _stopPropTask(self):
        if self.task is not None:
            taskMgr.remove(self.task)
            self.task = None

    def _tickProp(self, task):
        if self._destroyed or self._paused or self.anchor.isEmpty():
            self.task = None
            return Task.done
        self.propUpdate(_clock.getFrameTime() - self._animStart)
        return Task.cont

    def setPaused(self, paused):
        if self._destroyed or paused == self._paused:
            return
        self._paused = paused
        if paused:
            if self.spinInterval is not None:
                self.spinInterval.pause()
            self._stopPropTask()
            if self.actor is not None:
                if self.actor.holidayAnimations is not None:
                    self.actor.holidayAnimations.pause(True)
                if self.spin:
                    self.actor.stopBlink()
                    self.actor.pose(self.staticAnim or 'neutral', 0)
            if self.pet is not None:
                appearance = getattr(self.pet, 'holidayAppearance', None)
                if appearance is not None and appearance.pulse is not None:
                    appearance.pulse.pause()
                if self.spin:
                    self.pet.pose(self.staticAnim or 'neutralHappy', 0)
        else:
            if self.spinInterval is not None:
                self.spinInterval.loop()
            self._startPropTask()
            if self.actor is not None:
                if self.actor.holidayAnimations is not None:
                    self.actor.holidayAnimations.pause(False)
                if self.spin:
                    self.actor.loop(self.staticAnim or 'neutral')
                    self.actor.startBlink()
            if self.pet is not None:
                appearance = getattr(self.pet, 'holidayAppearance', None)
                if appearance is not None and appearance.pulse is not None:
                    appearance.pulse.loop()
                if self.spin:
                    self.pet.loop(self.staticAnim or 'neutralHappy')

    def destroy(self):
        if self._destroyed:
            return
        self._destroyed = True
        self._paused = True
        if self.spinInterval is not None:
            self.spinInterval.pause()
            self.spinInterval = None
        self._stopPropTask()
        if self.actor is not None:
            self.actor.stopBlink()
            self.actor.delete()
            self.actor = None
        if self.pet is not None:
            self.pet.delete()
            self.pet = None
        if self.anchor is not None and not self.anchor.isEmpty():
            self.anchor.removeNode()
        self.anchor = None
