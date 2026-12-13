"""Apply reversible holiday cosmetics to a stock Doodle actor."""

from direct.directnotify.DirectNotifyGlobal import directNotify
from direct.interval.IntervalGlobal import LerpScaleInterval, Sequence
from panda3d.core import Texture, Vec3, Vec4
from toontown.pets import PetDNA


TEXTURES = 'phase_4/maps/cosmetics/holiday-doodle-'
PROPS = 'phase_4/models/props/cosmetics/holiday-doodle-'
OPTIONAL_PARTS = PetDNA.HeadParts + PetDNA.EarParts + PetDNA.NoseParts + PetDNA.TailParts
LOOKS = ('reindeer', 'elf')


class HolidayDoodleAppearance:
    notify = directNotify.newCategory('HolidayDoodleAppearance')

    def __init__(self, pet):
        self.pet = pet
        self.look = ''
        self.stockColor = None
        self.stockParts = []
        self.neckMount = None
        self.pulse = None

    def clear(self):
        if self.pulse is not None:
            self.pulse.pause()
            self.pulse = None
        if self.neckMount is not None:
            joint, mount = self.neckMount
            joint.removeNetTransform(mount.node())
            mount.removeNode()
            self.neckMount = None
        for part, state, stashed in self.stockParts:
            part.setState(state)
            if stashed and not part.isStashed():
                part.stash()
            elif not stashed and part.isStashed():
                part.unstash()
        if self.stockParts:
            self.pet.color = self.stockColor
            self.stockColor = None
            self.stockParts.clear()
        self.look = ''

    def setLook(self, look):
        self.clear()
        if not look:
            return True
        try:
            self.__apply(look)
        except Exception as error:
            self.clear()
            self.notify.warning('Could not apply %s Doodle cosmetics: %s' % (look, error))
            return False
        self.look = look
        return True

    def __apply(self, look):
        reindeer = look == 'reindeer'
        texture = loader.loadTexture(TEXTURES + look + '-body.png')
        texture.setMinfilter(Texture.FTLinear)
        texture.setMagfilter(Texture.FTLinear)
        ears = 'dogEars' if reindeer else 'catEars'
        earTexture = None if reindeer else loader.loadTexture(PetDNA.EarTextures[ears])

        # Load all required art before changing the visible actor.
        antlers = nose = hat = None
        if reindeer:
            antlers = loader.loadModel(PROPS + 'reindeer-antlers.bam')
            nose = loader.loadModel(PROPS + 'reindeer-nose.bam')
            pivot = nose.find('**/nose-pulse')
            if pivot.isEmpty():
                raise ValueError('Reindeer nose has no nose-pulse node')
        else:
            hat = loader.loadModel(PROPS + 'elf-hat.bam')

        parts = {}
        for name in ['body', 'leftFoot', 'rightFoot'] + OPTIONAL_PARTS:
            part = self.pet.find('**/' + name)
            if part.isEmpty():
                part = self.pet.find('**/@@' + name)
            if part.isEmpty():
                raise ValueError('Stock Doodle is missing part ' + name)
            parts[name] = part
        self.stockColor = self.pet.color
        self.stockParts = [(part, part.getState(), part.isStashed()) for part in parts.values()]

        # This is the same animated joint used for both the shop and world actors.
        bundle = self.pet.getPartBundle('modelRoot')
        joint = bundle.findChild('joint_neck') if bundle is not None else None
        if not joint:
            raise ValueError('Stock Doodle is missing joint_neck')
        mount = self.pet.exposeJoint(None, 'modelRoot', 'joint_neck')
        self.neckMount = (joint, mount)
        if reindeer:
            antlers.reparentTo(mount)
            nose.reparentTo(mount)
        else:
            hat.reparentTo(mount)

        fur = Vec4(0.73, 0.43, 0.24, 1) if reindeer else Vec4(1.0, 0.82, 0.61, 1)
        boots = Vec4(0.27, 0.13, 0.08, 1) if reindeer else Vec4(0.73, 0.10, 0.18, 1)
        self.pet.color = fur  # Pet.eyesClose uses this color around the eyelids.
        parts['body'].setTexture(texture, 1)
        parts['body'].setColor(1, 1, 1, 1)
        for name in ('leftFoot', 'rightFoot'):
            parts[name].setTextureOff(2)
            parts[name].setColor(boots)

        visible = (ears, 'bunnyTail') if reindeer else (ears, 'bunnyTail', 'ovalNose')
        for name in OPTIONAL_PARTS:
            part = parts[name]
            if name in visible:
                part.setColor(fur)
                if part.isStashed():
                    part.unstash()
            elif not part.isStashed():
                part.stash()
        if not reindeer:
            parts[ears].setTexture(earTexture, 1)
            parts['ovalNose'].setColor(0.83, 0.43, 0.34, 1)
            return

        normal = Vec3(1, 1, 1)
        bright = Vec3(1.09, 1.09, 1.09)
        self.pulse = Sequence(
            LerpScaleInterval(pivot, 0.85, bright, startScale=normal, blendType='easeInOut'),
            LerpScaleInterval(pivot, 0.85, normal, startScale=bright, blendType='easeInOut'),
        )
        self.pulse.loop()
