import string
from panda3d.core import CollisionNode, CollisionSegment, CollisionHandlerQueue, CollisionTraverser
from . import LevelConstants

def hasFloorBelow(geom, toon):
    """Check a restored position against the facility's loaded floor collision."""
    from toontown.toonbase import ToontownGlobals
    pos = toon.getPos(geom)
    # Allow jumping/falling positions and a little network rounding at floor
    # height, but reject coordinates outside the map or below its floor.
    node = CollisionNode('resumeFloorProbe')
    node.setFromCollideMask(ToontownGlobals.FloorBitmask)
    node.setIntoCollideMask(0)
    node.addSolid(CollisionSegment(pos.x, pos.y, pos.z + 1,
                                   pos.x, pos.y, pos.z - 50))
    probe = geom.attachNewNode(node)
    queue = CollisionHandlerQueue()
    traverser = CollisionTraverser('resumeFloorProbe')
    traverser.addCollider(probe, queue)
    try:
        traverser.traverse(geom)
        return queue.getNumEntries() > 0
    finally:
        traverser.removeCollider(probe)
        probe.removeNode()

def getZoneNum2Node(levelModel, logFunc = lambda str: str):

    def findNumberedNodes(baseString, model, caseInsens = 1):
        srch = '**/%s*' % baseString
        if caseInsens:
            srch += ';+i'
        potentialNodes = model.findAllMatches(srch)
        num2node = {}
        for potentialNode in potentialNodes:
            name = potentialNode.getName()
            logFunc('potential match for %s: %s' % (baseString, name))
            name = name[len(baseString):]
            numDigits = 0
            while numDigits < len(name):
                if name[numDigits] not in string.digits:
                    break
                numDigits += 1

            if numDigits == 0:
                continue
            num = int(name[:numDigits])
            if num == LevelConstants.UberZoneEntId:
                logFunc('warning: cannot use UberZone zoneNum (%s). ignoring %s' % (LevelConstants.UberZoneEntId, potentialNode))
                continue
            if num < LevelConstants.MinZoneNum or num > LevelConstants.MaxZoneNum:
                logFunc('warning: zone %s is out of range. ignoring %s' % (num, potentialNode))
                continue
            if num in num2node:
                logFunc('warning: zone %s already assigned to %s. ignoring %s' % (num, num2node[num], potentialNode))
                continue
            num2node[num] = potentialNode

        return num2node

    zoneNum2node = findNumberedNodes('zone', levelModel)
    zoneNum2node[LevelConstants.UberZoneEntId] = levelModel
    return zoneNum2node
