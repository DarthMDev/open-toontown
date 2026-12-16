from direct.directnotify import DirectNotifyGlobal
from otp.distributed.OTPInternalRepository import OTPInternalRepository
from otp.distributed.OtpDoGlobals import *

class ToontownInternalRepository(OTPInternalRepository):
    notify = DirectNotifyGlobal.directNotify.newCategory('ToontownInternalRepository')
    GameGlobalsId = OTP_DO_ID_TOONTOWN

    def __init__(self, baseChannel, serverId=None, dcFileNames=None, dcSuffix='AI', connectMethod=None, threadedNet=None):
        OTPInternalRepository.__init__(self, baseChannel, serverId, dcFileNames, dcSuffix, connectMethod, threadedNet)
        # the party UberDOG's messages to the party manager of every district
        self.netMessenger.register(1, 'partyUdToAllAi')

    def createDgUpdateToDoId(self, dcName, fieldName, doId, args, channelId=None):
        """The datagram that updates a field of the object with this doId (a global object, or a district's manager), or None."""
        dclass = None
        for name in (dcName + self.dcSuffix, dcName + 'AI', dcName):       # (a class is registered under the name of its code class)
            dclass = self.dclassesByName.get(name)
            if dclass is not None:
                break
        field = dclass.getFieldByName(fieldName) if dclass is not None else None
        if field is None:
            self.notify.warning('createDgUpdateToDoId: no field %s.%s' % (dcName, fieldName))
            return None
        return field.aiFormatUpdate(doId, channelId or doId, self.ourChannel, args)

    def sendUpdateToDoId(self, dcName, fieldName, doId, args, channelId=None):
        dg = self.createDgUpdateToDoId(dcName, fieldName, doId, args, channelId)
        if dg is not None:
            self.send(dg)

    def addPostSocketClose(self, dg):
        """Send this datagram if this process's connection is lost (it crashed or was stopped)."""
        self.addPostRemove(dg)

    def handleDatagram(self, di):
        """One bad message (an error in some object's delete or update handler) must not take the whole district down:
        log it and carry on with the next message."""
        try:
            OTPInternalRepository.handleDatagram(self, di)
        except Exception:
            import traceback
            self.notify.warning('error while handling a message, ignored:\n%s' % traceback.format_exc())

    def _isValidPlayerLocation(self, parentId, zoneId):
        if zoneId < 1000 and zoneId != 1:
            return False

        return True
