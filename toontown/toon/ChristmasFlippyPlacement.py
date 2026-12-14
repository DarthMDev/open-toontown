"""Find a local, visible Toon and teleport-hole footprint on the stock collision scene."""

from panda3d.core import (
    BitMask32, CollisionHandlerQueue, CollisionNode, CollisionRay, CollisionSegment, CollisionSphere,
    CollisionTraverser, Point2, Point3, Vec3,
)
from otp.otpbase import OTPGlobals


# The stock arrival track opens its hole 2.4 units behind the actor.
ARRIVAL_HOLE_OFFSET = 2.4
TOON_TOP = 4.75  # Includes Flippy's provisional Santa Cap.
RIM_OFFSETS = (1.25, -1.25)
OFFSETS = ((2.8, 5.8), (-2.8, 5.8), (3.6, 4.4), (-3.6, 4.4), (4.1, 2.4), (-4.1, 2.4))


def contacts(scene, probes):
    """Return the nearest contact per probe; nothing remains in a game traverser."""
    root = scene.attachNewNode('christmas-flippy-probes')
    queue = CollisionHandlerQueue()
    traversal = CollisionTraverser('christmas-flippy-placement')
    try:
        for name, mask, solid in probes:
            node = CollisionNode(name)
            node.setFromCollideMask(mask)
            node.setIntoCollideMask(BitMask32.allOff())
            node.addSolid(solid)
            traversal.addCollider(root.attachNewNode(node), queue)
        traversal.traverse(scene)
        queue.sortEntries()
        hits = {}
        for entry in queue.getEntries():
            name = entry.getFromNodePath().getName()
            if name not in hits:
                normal = entry.getSurfaceNormal(scene) if entry.hasSurfaceNormal() else Vec3(0)
                hits[name] = (entry.getSurfacePoint(scene), normal)
        return hits
    finally:
        traversal.clearColliders()
        root.removeNode()


def fitsView(scene, camera, lens, point):
    for dz in (.12, TOON_TOP):
        film = Point2()
        if (not lens.project(camera.getRelativePoint(scene, point + Vec3(0, 0, dz)), film)
                or abs(film.x) > .88 or abs(film.y) > .87):
            return False
    return True


def clearView(scene, camera, point):
    return not contacts(scene, [('see-actor', OTPGlobals.WallBitmask | OTPGlobals.CameraBitmask,
                                CollisionSegment(camera.getPos(scene), point + Vec3(0, 0, 2.6)))])


def findPlacement(scene, camera, lens, position, heading, waterLevel=None, occupied=()):
    """Try both sides and use a dry, level footprint or defer until later."""
    candidates, rays = [], []
    for forward in (heading, camera.getQuat(scene).getForward()):
        forward = Vec3(forward.x, forward.y, 0)
        if not forward.normalize():
            continue
        right = Vec3(forward.y, -forward.x, 0)
        for side, distance in OFFSETS:
            point = position + side * right + distance * forward
            if not fitsView(scene, camera, lens, point):
                continue
            if any((point.x - other.x)**2 + (point.y - other.y)**2 < 2.4**2 and abs(point.z - other.z) < 3
                   for other in occupied):
                continue
            index = len(candidates)
            away = Vec3(point.x - position.x, point.y - position.y, 0)
            away.normalize()
            portal = point + away * ARRIVAL_HOLE_OFFSET
            samples = [point, portal]
            # Sample the outer edges around both takeoff and landing holes.
            for center in (point, portal):
                samples.extend(center + offset * direction
                               for direction in (away, Vec3(away.y, -away.x, 0)) for offset in RIM_OFFSETS)
            candidates.append((point, portal, len(samples)))
            for sample, ground in enumerate(samples):
                rays.append((f'{index}:{sample}', OTPGlobals.FloorBitmask,
                             CollisionRay(ground.x, ground.y, position.z + 2, 0, 0, -1)))
    if not candidates:
        return None
    floors = contacts(scene, rays)
    cameraPosition = camera.getPos(scene)
    wall = OTPGlobals.WallBitmask
    sight = wall | OTPGlobals.CameraBitmask
    for index, (point, portal, count) in enumerate(candidates):
        sampleHits = [floors.get(f'{index}:{n}') for n in range(count)]
        if any(hit is None or hit[1].z < .95 for hit in sampleHits):
            continue
        height = sampleHits[0][0].z
        rim = [hit[0].z for hit in sampleHits]
        if (abs(height - position.z) > .65 or max(rim) - min(rim) > .20
                or (waterLevel is not None and min(rim) <= waterLevel + .08)):
            continue
        point, portal = Point3(point.x, point.y, height + .015), Point3(portal.x, portal.y, height)
        if not fitsView(scene, camera, lens, point):
            continue
        chest, head = point + Vec3(0, 0, 2.1), point + Vec3(0, 0, TOON_TOP - .2)
        probes = [
            ('legs', wall, CollisionSphere(point + Vec3(0, 0, 1.15), 1.18)),
            ('torso', wall, CollisionSphere(chest, 1.2)),
            ('head', wall, CollisionSphere(head - Vec3(0, 0, .65), 1.15)),
            ('arrival-hole', wall, CollisionSphere(portal + Vec3(0, 0, .4), 1.35)),
            ('approach', wall, CollisionSegment(position + Vec3(0, 0, 1.1), chest)),
            ('see-actor', sight, CollisionSegment(cameraPosition, chest)),
            ('see-head', sight, CollisionSegment(cameraPosition, head)),
            ('see-hole', sight, CollisionSegment(cameraPosition, portal + Vec3(0, 0, .2))),
        ]
        if not contacts(scene, probes):
            return point
    return None
