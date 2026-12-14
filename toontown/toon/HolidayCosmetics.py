"""Client-side animation for the equipped holiday cosmetics."""

from math import cos, sin, sqrt, tau

from direct.task.Task import Task
from panda3d.core import ClockObject, Texture

from . import AccessoryGlobals


_frames = {}
_clock = ClockObject.getGlobalClock()


def lightFrame(elapsed):
    phase = elapsed % 2.8
    if phase < .95:
        return 0  # A
    if 1.40 <= phase < 2.35:
        return 2  # B
    return 1     # Soft


def clothingFrames(softPath, softTexture):
    if softPath not in _frames:
        prefix = softPath[:-len('-soft.png')]
        frames = [loader.loadTexture(prefix + '-' + suffix + '.png', okMissing=True) for suffix in ('a', 'b')]
        for texture in frames:
            if texture:
                texture.setMinfilter(Texture.FTLinearMipmapLinear)
                texture.setMagfilter(Texture.FTLinear)
        _frames[softPath] = (frames[0] or softTexture, softTexture, frames[1] or softTexture)
    return _frames[softPath]


def clothingAnimation(pieces):
    lastFrame = None

    def update(elapsed):
        nonlocal lastFrame
        frame = lightFrame(elapsed)
        if frame != lastFrame:
            lastFrame = frame
            for node, frames in pieces:
                node.setTexture(frames[frame], 1)

    return update


def antlerTransform(head, style, stockTransform):
    species = style[0]
    length = 'long' if style[1] == 'l' else 'short'
    cranium = head.find('**/head' if species == 'd' else '**/head-' + length)
    pos, _, scale = stockTransform
    if cranium.isEmpty():
        return pos, (0, 0, 0), scale
    low, high = cranium.getTightBounds(head)
    y = max(pos[1], .075) if species in ('m', 'r') else pos[1]
    z = min(high.z - .15 * (high.z - low.z), pos[2] + .26)
    return (0, y, z), (0, 0, 0), ((high.x - low.x) * .57, (high.y - low.y) * .66, scale[2] * 1.7)


def antlerAnimation(model):
    a = model.find('**/bulbs-a')
    b = model.find('**/bulbs-b')
    if a.isEmpty() or b.isEmpty():
        return None
    lastFrame = None

    def update(elapsed):
        nonlocal lastFrame
        frame = lightFrame(elapsed)
        if frame != lastFrame:
            lastFrame = frame
            aLevel, bLevel = ((1, .50), (.80, .80), (.50, 1))[frame]
            a.setColorScale(aLevel, aLevel, aLevel, 1)
            b.setColorScale(bLevel, bLevel, bLevel, 1)

    return update


def santaCapTransform(head, style, stockTransform):
    length = 'long' if style[1] == 'l' else 'short'
    cranium = head.find('**/head' if style[0] == 'd' else '**/head-' + length)
    if cranium.isEmpty():
        pos, _, scale = stockTransform
        return pos, (0, 0, 0), scale
    low, high = cranium.getTightBounds(head)
    width, depth, height = high - low
    y = (low.y + high.y) * .5 + .02 * depth
    brimWidth = .63
    brimDepth = .76
    seat, crown = .32, min(width * .56, height * .63)
    if style[0] == 'd':
        # Seat the rounder cap forward while keeping the rear of the crown covered.
        y -= .08 * depth
        brimDepth = .88
        crown = max(crown, height * .70)
    elif style[0] in ('m', 'r'):
        # Keep the brim narrow at the ears, but cover the crown behind them.
        y -= (.06 if style[0] == 'r' else .025) * depth
        brimWidth, brimDepth = .55, .76
        seat = .29
    elif style[:2] == 'bl':
        # The long bear crown projects behind the short-bear fit.
        y -= .18 * depth
        brimDepth = .87
    return (0, y, high.z - seat * height), (0, 0, 0), (width * brimWidth * .94, depth * brimDepth, crown)


def giftSackTransform(size, stockTransform):
    pos, hpr, scale = stockTransform
    # Enlarge the visible silhouette without doubling the depth off the back.
    seat = {'s': .25, 'm': .17, 'l': .11}
    return (pos[0], pos[1] + seat[size], pos[2] - .12), hpr, (2 * scale[0], 1.6 * scale[1], 2 * scale[2])


def globeTransform(size):
    offsets = {'s': (.116, .238, -.155), 'm': (.015, .102, -.140), 'l': (-.054, .223, -.063)}
    pos, hpr, scale = AccessoryGlobals.BackpackTransTable[size]
    return tuple(value + offset for value, offset in zip(pos, offsets[size])), hpr, scale


def globeAnimation(model):
    flakes = [model.find('**/flake-%d' % i) for i in range(22)]
    if any(flake.isEmpty() for flake in flakes):
        return None
    snow = []
    for i, flake in enumerate(flakes):
        angle = i * 2.399963
        radius = .82 * sqrt((i + .5) / len(flakes))
        rise = sqrt(1.035 ** 2 - (radius + .058) ** 2)
        snow.append((flake, radius * cos(angle), radius * sin(angle), .26 + rise,
                     max(-.52, .26 - rise), i * .371 % 1, 5.0 + i % 5 * .57))
    nextFrame = 0

    def update(elapsed):
        nonlocal nextFrame
        if elapsed < nextFrame:
            return
        nextFrame = elapsed + .04
        for flake, x, y, ceiling, floor, phase, period in snow:
            progress = (elapsed / period + phase) % 1
            drift = .054 * sin(tau * progress)
            flake.setPos(x + drift, .75 + y, ceiling + (floor - ceiling) * progress)
            size = min(1, progress * 16, (1 - progress) * 16)
            flake.setScale(.25 + .75 * size)

    return update


def _ease(value):
    t = max(0, min(1, value))
    return t * t * (3 - 2 * t)


def surpriseAnimation(model):
    """Loop the original preview's hinged lid and waving elf on the equipped model."""
    lid = model.find('**/present-lid-hinge')
    elf = model.find('**/surprise-elf')
    arm = model.find('**/waving-elf-arm')
    if not elf.isEmpty():
        elf.hide()
    if lid.isEmpty() or elf.isEmpty() or arm.isEmpty():
        return None
    elf.setY(.76)
    nextFrame = 0

    def update(elapsed):
        nonlocal nextFrame
        if elapsed < nextFrame:
            return
        nextFrame = elapsed + .04
        t = elapsed % 6.4
        opening = _ease((t - 1.85) / .48) * (1 - _ease((t - 4.62) / .52))
        lid.setP(103 * opening)
        pop = _ease((t - 2.13) / .45) * (1 - _ease((t - 4.22) / .36))
        if pop:
            elf.show()
            elf.setZ(-.74 + pop * (1.37 + .045 * sin(tau * (t - 2.13) / .69)))
            arm.setR(-8 + 23 * sin(tau * (t - 2.13) / .55) * pop)
        else:
            elf.hide()

    return update


ORBIT_MODEL = 'phase_4/models/props/cosmetics/holiday-collection2-ornaments.bam'


def ornamentAnimation(model):
    baubles = [model.find('**/bauble-%d' % i) for i in range(5)]
    stars = [model.find('**/twinkle-%d' % i) for i in range(3)]
    if any(node.isEmpty() for node in baubles + stars):
        return None
    model.setZ(2.10)

    def update(elapsed):
        turn = tau * elapsed / 5.6
        for i, bauble in enumerate(baubles):
            angle = turn + tau * i / 5
            bob = .13 * sin(2 * angle + turn)
            bauble.setPos(1.50 * cos(angle), .83 * sin(angle), .32 * sin(angle) + bob)
            bauble.setHpr(i * 28 + elapsed * 30 % 360, 0, 12 * sin(angle))
        for i, star in enumerate(stars):
            angle = -.60 * turn + tau * i / 3 + .6
            star.setPos(1.73 * cos(angle), .56 * sin(angle), .58 + .22 * sin(angle + turn))
            star.setR(elapsed * 32 % 360)
            star.setScale(.60 + .40 * (.5 + .5 * cos(2 * turn + i * 1.8)))

    return update


class EquippedAnimations:
    """One task per animated Toon, shared across its equipped pieces and icon."""

    def __init__(self, toon):
        self.toon = toon
        self.slots = {}
        self.task = None
        self.paused = False

    def set(self, slot, update):
        if update is None:
            self.slots.pop(slot, None)
        else:
            self.slots[slot] = (update, _clock.getFrameTime())
            update(0)
        self.pause(self.paused)

    def pause(self, paused):
        self.paused = paused
        if self.slots and not paused:
            if self.task is None:
                self.task = taskMgr.add(self.tick, 'holiday-cosmetics')
        elif self.task is not None:
            taskMgr.remove(self.task)
            self.task = None

    def tick(self, task):
        if not self.toon.isHidden() and not self.toon.isStashed() and not self.toon.getParent().isEmpty():
            now = _clock.getFrameTime()
            for update, started in self.slots.values():
                update(now - started)
        return Task.cont
