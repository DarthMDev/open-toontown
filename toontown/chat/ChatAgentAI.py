from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobalAI import DistributedObjectGlobalAI


class ChatAgentAI(DistributedObjectGlobalAI):
    """The districts do not use the ChatAgent: typed chat goes from a client to the UberDOG and from there to the zone."""
    notify = DirectNotifyGlobal.directNotify.newCategory('ChatAgentAI')
