from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectUD import DistributedObjectUD

class DistributedToonUD(DistributedObjectUD):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedToonUD')

    def setDisconnectedState(self, todo0):
        pass

    def setGraceTimedOut(self, todo0):
        pass

    def setResumeContext(self, todo0):
        pass

    def requestSameInstanceTeleport(self, todo0):
        pass

    def sameInstanceTeleportResponse(self, todo0, todo1, todo2):
        pass
