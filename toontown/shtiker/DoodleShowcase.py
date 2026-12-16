"""Client-only Doodle model, decorative scenery, and silent animation previews."""

from math import cos, pi, sin

from direct.interval.IntervalGlobal import ActorInterval, Func, LerpPosInterval, Parallel, Sequence, Wait
from panda3d.core import (
    Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat, GeomVertexWriter,
    Point3,
)
from toontown.pets import Pet, PetTricks


# Screen-space extents of the illustrated inset. The actor has its own inset
# inside these edges, so costume controls remain outside its motion area.
LEFT, RIGHT, BOTTOM, TOP = -.863, -.097, -.244, .422


def addMeadow(parent):
    """Draw a small, static illustration with one untextured geometry batch."""
    vertices = GeomVertexData('doodle-meadow', GeomVertexFormat.getV3c4(), Geom.UHStatic)
    positions = GeomVertexWriter(vertices, 'vertex')
    colors = GeomVertexWriter(vertices, 'color')
    triangles = GeomTriangles(Geom.UHStatic)

    def polygon(points, palette):
        start = positions.getWriteRow()
        for (x, z), tint in zip(points, palette):
            positions.addData3f(LEFT + x * (RIGHT - LEFT), 0, BOTTOM + z * (TOP - BOTTOM))
            colors.addData4f(*tint)
        for i in range(1, len(points) - 1):
            triangles.addVertices(start, start + i, start + i + 1)

    def ellipse(x, z, width, height, tint):
        points = [(x, z)] + [(x + width * cos(i * pi / 12), z + height * sin(i * pi / 12))
                             for i in range(25)]
        polygon(points, [tint] * len(points))

    def hill(samples, tint):
        for i, (a, b) in enumerate(zip(samples, samples[1:])):
            x0, x1 = i / (len(samples) - 1), (i + 1) / (len(samples) - 1)
            polygon(((x0, 0), (x1, 0), (x1, b), (x0, a)), (tint,) * 4)

    pale, blue = (.87, .95, .94, 1), (.58, .81, .92, 1)
    polygon(((0, 0), (1, 0), (1, 1), (0, 1)), (pale, pale, blue, blue))
    ellipse(.78, .81, .132, .147, (.74, .87, .90, 1))
    ellipse(.78, .81, .083, .093, (.99, .94, .74, 1))
    for x, z, width in ((.19, .75, .125), (.38, .87, .112), (.83, .62, .115)):
        cloud = (.96, .985, .97, 1)
        ellipse(x, z, width, .046, cloud)
        ellipse(x - .035, z + .027, width * .48, .050, cloud)
        ellipse(x + .027, z + .030, width * .43, .054, cloud)
    hill((.30, .34, .40, .41, .36, .31, .28, .32, .38, .40, .36), (.66, .83, .76, 1))
    hill((.22, .24, .23, .21, .19, .20, .25, .28, .26, .21, .20), (.61, .79, .60, 1))
    hill((.13, .14, .15, .14, .13, .11, .12, .14, .16, .17, .15), (.69, .84, .57, 1))
    for x, z, tint in ((.13, .11, (.99, .93, .71, 1)), (.24, .065, (1, .84, .86, 1)),
                       (.78, .081, (.98, .92, .74, 1)), (.91, .12, (.98, .83, .86, 1))):
        ellipse(x, z - .017, .004, .022, (.41, .67, .46, 1))
        ellipse(x, z, .014, .012, tint)
        ellipse(x, z, .005, .005, (.97, .79, .49, 1))

    geom = Geom(vertices)
    geom.addPrimitive(triangles)
    node = GeomNode('doodle-meadow')
    node.addGeom(geom)
    scene = parent.attachNewNode(node, -1)
    scene.setLightOff()
    scene.setTwoSided(True)
    scene.setDepthTest(False)
    scene.setDepthWrite(False)


class DoodleShowcase:
    """One GUI Pet actor with exactly one ambient or demonstration interval."""

    idle = 'neutralHappy'
    floor = -.219
    jumpLift = .085
    # Some stock tricks travel sideways or dip below the idle paw line.
    # Keep their full motion visible without shrinking the resting preview.
    trickScale = {PetTricks.Tricks.JUMP: .73, PetTricks.Tricks.PLAYDEAD: .64, PetTricks.Tricks.ROLLOVER: .55,
                  PetTricks.Tricks.BACKFLIP: .40, PetTricks.Tricks.DANCE: .73}
    trickLift = {PetTricks.Tricks.JUMP: .058, PetTricks.Tricks.BEG: .04,
                 PetTricks.Tricks.PLAYDEAD: .035, PetTricks.Tricks.ROLLOVER: .052,
                 PetTricks.Tricks.BACKFLIP: .012, PetTricks.Tricks.DANCE: .05}

    def __init__(self, parent, dna, look):
        self.anchor = parent.attachNewNode('doodle-showcase')
        self.anchor.setPos(-.48, -1, self.floor)
        self.anchor.setDepthTest(True)
        self.anchor.setDepthWrite(True)
        self.motion = self.anchor.attachNewNode('doodle-preview-motion')
        self.pet = Pet.Pet(forGui=1)
        self.pet.setDNA(list(dna))
        self.pet.reparentTo(self.motion)
        self.pet.setH(155)
        self.pet.dropShadow.hide()
        self.track = None
        self.look = None
        self.setLook(look)

    def stop(self):
        if self.track is not None:
            self.track.pause()
            self.track = None
        self.pet.stop()
        self.motion.setZ(0)

    def delete(self):
        self.stop()
        self.pet.delete()
        self.anchor.removeNode()

    def setLook(self, look):
        if look == self.look:
            return
        self.stop()
        self.look = look
        self.pet.setHolidayAppearance(look)
        self.pet.setPos(0, 0, 0)
        self.pet.setScale(1)
        self.pet.pose(self.idle, 0)
        self.pet.update(force=True)
        low, high = self.pet.getGeomNode().getTightBounds(self.motion)
        self.centerX = (low.x + high.x) / 2
        self.foot = low.z
        self.restScale = min(.655 / (high.x - low.x), .544 / (high.z - low.z))
        self.startAmbient()

    def frame(self, scale, lift=0):
        self.pet.setScale(scale)
        self.pet.setPos(-self.centerX * scale, 0, lift - self.foot * scale)

    def frameTrick(self, trick):
        self.frame(self.restScale * self.trickScale.get(trick, .82), self.trickLift.get(trick, 0))

    def startAmbient(self):
        self.motion.setZ(0)
        self.frame(self.restScale)
        self.track = Sequence(
            Func(self.pet.loop, self.idle), Wait(7.5),
            Func(self.pet.loop, 'walkHappy'), Wait(2.4),
            Func(self.pet.loop, self.idle), Wait(8.5),
            Func(self.pet.loop, 'run'), Wait(1.6),
            autoFinish=0,
        )
        self.track.loop()

    def playTrick(self, trick):
        self.stop()
        self.frameTrick(trick)
        anims = PetTricks.TrickAnims[trick]
        if isinstance(anims, tuple):
            animation = Sequence(*(ActorInterval(self.pet, anim) for anim in anims))
        elif trick == PetTricks.Tricks.ROLLOVER:
            animation = Sequence(ActorInterval(self.pet, anims),
                                 ActorInterval(self.pet, anims, playRate=-1.0))
        elif trick == PetTricks.Tricks.SPEAK:
            animation = ActorInterval(self.pet, anims, startFrame=10)
        elif trick == PetTricks.Tricks.JUMP:
            landing = Point3(0, 0, 0)
            apex = Point3(0, 0, self.jumpLift)
            lift = Sequence(Wait(.36), LerpPosInterval(self.motion, .35, apex, startPos=landing, blendType='easeOut'),
                            LerpPosInterval(self.motion, .45, landing, startPos=apex, blendType='easeIn'))
            animation = Parallel(ActorInterval(self.pet, anims), lift)
        else:
            animation = ActorInterval(self.pet, anims)
        self.track = Sequence(animation, Func(self.startAmbient), autoFinish=0)
        self.track.start()
