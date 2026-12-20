import json
import time
import traceback
import os
from datetime import datetime

from direct.directnotify import DirectNotifyGlobal
from direct.distributed.DistributedObjectGlobalUD import DistributedObjectGlobalUD
from direct.distributed.PyDatagram import PyDatagram
from direct.distributed.MsgTypes import (
    CLIENTAGENT_ADD_POST_REMOVE,
    CLIENTAGENT_CLEAR_POST_REMOVES,
    CLIENTAGENT_CLOSE_CHANNEL,
    CLIENTAGENT_EJECT,
    CLIENTAGENT_OPEN_CHANNEL,
    CLIENTAGENT_REMOVE_SESSION_OBJECT,
    CLIENTAGENT_SET_CLIENT_ID,
    STATESERVER_OBJECT_DELETE_RAM
)

from otp.otpbase import OTPGlobals

from otp.login import NameJudge
from toontown.makeatoon import Makeover
from toontown.makeatoon.NameGenerator import NameGenerator
from toontown.toon.ToonDNA import ToonDNA
from toontown.toonbase import TTLocalizer, ToontownGlobals

# the moderator panel (docker/auth_service.py) marks banned accounts in the sign-in list
USERS_FILE = '/ot/data/users.json'


def isBanned(playToken):
    try:
        with open(USERS_FILE) as f:
            user = json.load(f).get('users', {}).get(str(playToken).strip().lower())
        return bool(user and user.get('banned'))
    except Exception:
        return False                    # no sign-in list (a local test server): nobody is banned


TOKEN_SECRET_FILE = '/ot/data/mod/secret'


def tokenUser(token):
    """
    The account name for a valid game session token, else None. This is the same check as play_user() in
    docker/auth_service.py (a token is "name|expires|version|signature", signed with the server's secret; the version
    must still match the account's "tokver", which a password change bumps). Keep the two in step.
    """
    import hmac
    import hashlib
    try:
        name, exp, ver, sig = str(token).strip().split('|')
        with open(TOKEN_SECRET_FILE) as f:
            secret = bytes.fromhex(f.read().strip())
        good = hmac.new(secret, ('play|%s|%s|%s' % (name, exp, ver)).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good) or int(exp) < time.time():
            return None
        with open(USERS_FILE) as f:
            user = json.load(f).get('users', {}).get(name)
        if not user or user.get('banned') or int(ver) != int(user.get('tokver', 0)):
            return None
        return name
    except Exception:
        return None


class AccountDB:
    """
    AccountDB is the base class for all account database interface implementations.
    """

    def __init__(self, loginManager):
        self.loginManager = loginManager

    def lookup(self, playToken, callback):
        raise NotImplementedError('lookup')  # Must be overridden by subclass.

    def storeAccountId(self, databaseId, accountId, callback):
        raise NotImplementedError('storeAccountId')  # Must be overridden by subclass.


class DeveloperAccountDB(AccountDB):

    def __init__(self, loginManager):
        AccountDB.__init__(self, loginManager)

        # Setup the accountToId dictionary
        self.accountDbFilePath = config.GetString('accountdb-local-file', 'astron/databases/accounts.json')
        # Load the JSON file if it exists.
        if os.path.exists(self.accountDbFilePath):
            with open(self.accountDbFilePath, 'r') as file:
                self.accountToId = json.load(file)
        else:
            # If not, create a blank file.
            self.accountToId = {}
            with open(self.accountDbFilePath, 'w') as file:
                json.dump(self.accountToId, file)

    def lookup(self, playToken, callback):
        # Check if this play token exists in the accountsToId:
        if playToken not in self.accountToId:
            # It is not, so we'll associate them with a brand new account object.
            # Get the default access level from config.
            accessLevel = config.GetString('default-access-level', "SYSTEM_ADMIN")
            if accessLevel not in OTPGlobals.AccessLevelName2Int:
                self.loginManager.notify.warning(f'Access Level "{accessLevel}" isn\'t defined.  Reverting back to SYSTEM_ADMIN')
                accessLevel = "SYSTEM_ADMIN"

            callback({'success': True,
                      'accountId': 0,
                      'databaseId': playToken,
                      'accessLevel': accessLevel})
        else:
            def handleAccount(dclass, fields):
                if dclass != self.loginManager.air.dclassesByName['AstronAccountUD']:
                    result = {'success': False,
                              'reason': 'Your account object (%s) was not found in the database!' % dclass}
                else:
                    # We already have an account object, so we'll just return what we have.
                    result = {'success': True,
                              'accountId': self.accountToId[playToken],
                              'databaseId': playToken,
                              'accessLevel': fields.get('ACCESS_LEVEL', 'NO_ACCESS')}

                callback(result)

            # Query the account from Astron to verify its existance. We need to get
            # the ACCESS_LEVEL field anyways.
            # TODO: Add a timeout timer?
            self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId,
                                                          self.accountToId[playToken], handleAccount,
                                                          self.loginManager.air.dclassesByName['AstronAccountUD'],
                                                          ('ACCESS_LEVEL',))

    def storeAccountId(self, databaseId, accountId, callback):
        if databaseId not in self.accountToId:
            self.accountToId[databaseId] = accountId
            with open(self.accountDbFilePath, 'w') as file:
                json.dump(self.accountToId, file, indent=2)
            callback(True)
        else:
            self.loginManager.notify.warning(f"Attempted to store user {databaseId} with account {accountId} even though it already exists!")
            callback(False)

class GameOperation:

    def __init__(self, loginManager, sender):
        self.loginManager = loginManager
        self.sender = sender
        self.callback = None

    def setCallback(self, callback):
        self.callback = callback

    def _handleDone(self):
        # Deletes the sender from either sender2loginOperation or account2operation
        # depending on the type of operation we are running.
        if self.__class__.__name__ == 'LoginOperation':
            del self.loginManager.sender2loginOperation[self.sender]
        else:
            del self.loginManager.account2operation[self.sender]

    def _handleCloseConnection(self, reason=''):
        # Closes either the sender connection or the sender account
        # depending on the type of operation we are running, and then
        # finishes off this operation.
        if self.__class__.__name__ == 'LoginOperation':
            self.loginManager.closeConnection(self.sender, reason=reason)
        else:
            self.loginManager.closeConnection(self.sender, reason=reason, isAccount=True)

        self._handleDone()


class LoginOperation(GameOperation):

    def __init__(self, loginManager, sender):
        GameOperation.__init__(self, loginManager, sender)
        self.playToken = ''
        self.databaseId = 0
        self.accountId = 0
        self.account = None

    def start(self, playToken):
        # The web game sends a signed session token. Until every player has the new page, a bare account name is still
        # accepted; once "login-token-required" is on, only a valid token gets in.
        if '|' in str(playToken):
            name = tokenUser(playToken)
            if not name:
                self.loginManager.air.writeServerEvent('bad-login-token', self.sender, str(playToken).split('|')[0][:30])
                self._handleCloseConnection('Your sign-in has expired. Please sign in again.')
                return
            playToken = name
        elif config.GetBool('login-token-required', 0) and os.path.exists(USERS_FILE):
            self.loginManager.air.writeServerEvent('login-token-missing', self.sender, str(playToken)[:30])
            self._handleCloseConnection('Please update the game and sign in again.')
            return
        self.playToken = playToken
        if isBanned(playToken):
            self.loginManager.air.writeServerEvent('banned-login', self.sender, self.playToken)
            self._handleCloseConnection('This account has been banned.')
            return
        self.loginManager.accountDb.lookup(playToken, self.__handleLookup)

    def __handleLookup(self, result):
        # This is a callback function that will be called by the lookup function
        # of the AstronLoginManager's account DB interface. It processes the
        # lookup function's result & determines which operation should run next.
        if not result.get('success'):
            # The play token was rejected!
            self.loginManager.air.writeServerEvent('play-token-rejected', self.sender, self.playToken)
            self._handleCloseConnection(result.get('reason', 'The accounts database rejected your play token.'))
            return

        # Grab the databaseId, accessLevel, and the accountId from the result.
        self.databaseId = result.get('databaseId', 0)
        self.accessLevel = result.get('accessLevel', 0)
        accountId = result.get('accountId', 0)
        if accountId:
            # There is an account ID, so let's retrieve the associated account.
            self.accountId = accountId
            self.__handleRetrieveAccount()
        else:
            # There is no account ID, so let's create a new account.
            self.__handleCreateAccount()

    def __handleRetrieveAccount(self):
        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.accountId,
                                                      self.__handleAccountRetrieved)

    def __handleAccountRetrieved(self, dclass, fields):
        # Checks if the queried object is valid and if it is, calls
        # the __handleSetAccount function. Otherwise, the connection is closed.
        if dclass != self.loginManager.air.dclassesByName['AstronAccountUD']:
            # This is not an account object! Close the connection.
            self._handleCloseConnection('Your account object (%s) was not found in the database!' % dclass)
            return

        # We can now call the __handleSetAccount function.
        self.account = fields
        self.__handleSetAccount()

    def __handleCreateAccount(self):
        self.account = {'ACCOUNT_AV_SET': [0] * 6,
                        'ESTATE_ID': 0,
                        'ACCOUNT_AV_SET_DEL': [],
                        'CREATED': time.ctime(),
                        'LAST_LOGIN': time.ctime(),
                        'ACCOUNT_ID': str(self.databaseId),
                        'ACCESS_LEVEL': self.accessLevel}

        self.loginManager.air.dbInterface.createObject(self.loginManager.air.dbId,
                                                       self.loginManager.air.dclassesByName['AstronAccountUD'],
                                                       self.account, self.__handleAccountCreated)

    def __handleAccountCreated(self, accountId):
        # This function handles successful & unsuccessful account creations.
        if not accountId:
            # If we don't have an accountId, then that means the database was unable
            # to create an account object for us, for whatever reason. Close the connection.
            self.notify.warning('Database failed to create an account object!')
            self._handleCloseConnection('Your account object could not be created in the game database.')
            return

        # Otherwise, the account object was created successfully!
        self.loginManager.air.writeServerEvent('account-created', accountId)

        # We can now call the __storeAccountId function.
        self.accountId = accountId
        self.__storeAccountId()

    def __storeAccountId(self):
        self.loginManager.accountDb.storeAccountId(self.databaseId, self.accountId, self.__handleAccountIdStored)

    def __handleAccountIdStored(self, success=True):
        if not success:
            # The account bridge was unable to store the account ID,
            # for whatever reason. Close the connection.
            self._handleCloseConnection('The account server could not save your account database ID!')
            return

        # We are all set with account creation now! It's time to call the __handleSetAccount function.
        self.__handleSetAccount()

    def __handleSetAccount(self):
        # if somebody's already logged into this account, disconnect them
        datagram = PyDatagram()
        datagram.addServerHeader(self.loginManager.GetAccountConnectionChannel(self.accountId),
                                 self.loginManager.air.ourChannel, CLIENTAGENT_EJECT)
        datagram.addUint16(100)
        datagram.addString('This account has been logged in elsewhere.')
        self.loginManager.air.send(datagram)

        # add connection to account channel
        datagram = PyDatagram()
        datagram.addServerHeader(self.sender, self.loginManager.air.ourChannel, CLIENTAGENT_OPEN_CHANNEL)
        datagram.addChannel(self.loginManager.GetAccountConnectionChannel(self.accountId))
        self.loginManager.air.send(datagram)

        # set sender channel to represent account affiliation
        datagram = PyDatagram()
        datagram.addServerHeader(self.sender, self.loginManager.air.ourChannel, CLIENTAGENT_SET_CLIENT_ID)
        datagram.addChannel(self.accountId << 32)  # accountId is in high 32 bits, 0 in low (no avatar).
        self.loginManager.air.send(datagram)

        # set client state to established, thus un-sandboxing the sender
        self.loginManager.air.setClientState(self.sender, 2)

         # Update the last login timestamp.
        self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.accountId,
                                                       self.loginManager.air.dclassesByName['AstronAccountUD'],
                                                       {'LAST_LOGIN': time.ctime(),
                                                        'ACCOUNT_ID': str(self.databaseId),
                                                        'ACCESS_LEVEL': self.accessLevel})

        responseData = {
            'returnCode': 0,
            'respString': '',
            'accountNumber': self.sender,
            'createFriendsWithChat': 'YES',
            'chatCodeCreationRule': 'YES',
            'access': 'FULL',
            'WhiteListResponse': 'YES',
            'typedWhispersEnabled': bool(getattr(getattr(self.loginManager.air, 'toonPresence', None),
                                                 'typedWhispersEnabled', False)),
            'lastLoggedInStr': self.getLastLoggedInStr(),
            'accountDays': self.getAccountDays(),
            'serverTime': int(time.time()),
            'toonAccountType': 'NO_PARENT_ACCOUNT',
            'userName': str(self.databaseId)
        }
        responseBlob = json.dumps(responseData)
        self.loginManager.sendUpdateToChannel(self.sender, 'loginResponse', [responseBlob])
        self._handleDone()

    def getLastLoggedInStr(self):
        lastLoggedInStr = ''
        if hasattr(self.loginManager.air, 'toontownTimeManager') and self.loginManager.air.toontownTimeManager:
            lastLoggedInStr = datetime.strftime(self.loginManager.air.toontownTimeManager.getCurServerDateTime(),
                                                self.loginManager.air.toontownTimeManager.formatStr)

        return lastLoggedInStr

    def getAccountCreationDate(self):
        accountCreationDate = self.account.get('CREATED', '')
        try:
            accountCreationDate = datetime.fromtimestamp(time.mktime(time.strptime(accountCreationDate)))
        except ValueError:
            accountCreationDate = ''

        return accountCreationDate

    def getAccountDays(self):
        accountCreationDate = self.getAccountCreationDate()
        accountDays = -1
        if accountCreationDate:
            now = datetime.fromtimestamp(time.mktime(time.strptime(time.ctime())))
            accountDays = abs((now - accountCreationDate).days)

        return accountDays


class AvatarOperation(GameOperation):

    def __init__(self, loginManager, sender):
        GameOperation.__init__(self, loginManager, sender)
        self.account = None
        self.avList = []

    def start(self):
        self.__handleRetrieveAccount()

    def __handleRetrieveAccount(self):
        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.sender,
                                                      self.__handleAccountRetrieved)

    def __handleAccountRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['AstronAccountUD']:
            # This is not an account object! Close the connection:
            self._handleCloseConnection('Your account object (%s) was not found in the database!' % dclass)
            return

        # Set the account & avList:
        self.account = fields
        self.avList = self.account['ACCOUNT_AV_SET']

        # Sanitize the avList, just in case it is too long/short:
        self.avList = self.avList[:6]
        self.avList += [0] * (6 - len(self.avList))

        # We're done; run the callback, if any:
        if self.callback is not None:
            self.callback()


class GetAvatarsOperation(AvatarOperation):

    def __init__(self, loginManager, sender):
        AvatarOperation.__init__(self, loginManager, sender)
        self.setCallback(self._handleQueryAvatars)
        self.pendingAvatars = None
        self.avatarFields = None

    def _handleQueryAvatars(self):
        # Now, we will query the avatars that exist in the account.
        self.pendingAvatars = set()
        self.avatarFields = {}

        # Loop through the list of avatars:
        for avId in self.avList:
            if avId:
                # This index contains an avatar! Add it to the pending avatars.
                self.pendingAvatars.add(avId)

                # This is our callback function that queryObject
                # will call when done querying each avatar object.
                def response(dclass, fields, avId=avId):
                    if dclass != self.loginManager.air.dclassesByName['DistributedToonUD']:
                        # The dclass is invalid! Close the connection:
                        self._handleCloseConnection('One of the account\'s avatars is invalid! dclass = %s, expected = %s' % (
                            dclass, self.loginManager.air.dclassesByName['DistributedToonUD'].getName()))
                        return

                    # Otherwise, we're all set! Add the queried avatar fields to the
                    # avatarFields array, remove from the pending list, and call the
                    # __handleSendAvatars function.
                    self.avatarFields[avId] = fields
                    self.pendingAvatars.remove(avId)
                    if not self.pendingAvatars:
                        self.__handleSendAvatars()

                # Query the avatar object.
                self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, avId, response)

        if not self.pendingAvatars:
            # No pending avatars! Call the __handleSendAvatars function:
            self.__handleSendAvatars()

    def __handleSendAvatars(self):
        potentialAvatars = []
        for avId, fields in list(self.avatarFields.items()):
            index = self.avList.index(avId)
            wishNameState = fields.get('WishNameState', [''])[0]
            name = fields['setName'][0]
            nameState = 0
            if wishNameState == 'OPEN':
                nameState = 1
            elif wishNameState == 'PENDING':
                nameState = 2
            elif wishNameState == 'APPROVED':
                nameState = 3
                name = fields['WishName'][0]
            elif wishNameState == 'REJECTED':
                nameState = 4
            elif wishNameState == 'LOCKED':
                nameState = 0
            else:
                # unknown name state.
                nameState = 0

            potentialAvatars.append([avId, name, fields['setDNAString'][0], index, nameState])

        self.loginManager.sendUpdateToAccountId(self.sender, 'avatarListResponse', [potentialAvatars])
        self._handleDone()


class CreateAvatarOperation(GameOperation):

    def __init__(self, loginManager, sender):
        GameOperation.__init__(self, loginManager, sender)
        self.avPosition = None
        self.avDNA = None

    def start(self, avDNA, avPosition):
        # First, perform some basic sanity checking.
        if avPosition >= 6:
            # This index is invalid! Close the connection.
            self._handleCloseConnection('Invalid index specified!')
            return

        # Check if this DNA is valid:
        dna = ToonDNA()
        valid = dna.isValidNetString(avDNA)
        if not valid:
            # This DNA is invalid! Close the connection.
            self._handleCloseConnection('Invalid DNA specified!')
            return

        # Store these values:
        self.avPosition = avPosition
        self.avDNA = avDNA

        # Now we can query their account.
        self.__handleRetrieveAccount()

    def __handleRetrieveAccount(self):
        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.sender,
                                                      self.__handleAccountRetrieved)

    def __handleAccountRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['AstronAccountUD']:
            # This is not an account object! Close the connection.
            self._handleCloseConnection('Your account object (%s) was not found in the database!' % dclass)
            return

        # Now we will get our avList.
        self.account = fields
        self.avList = self.account['ACCOUNT_AV_SET']

        # We will now sanitize the avList.
        self.avList = self.avList[:6]
        self.avList += [0] * (6 - len(self.avList))

        # Check if the index is open:
        if self.avList[self.avPosition]:
            # This index is not open! Close the connection.
            self._handleCloseConnection('This avatar slot is already taken by another avatar!')
            return

        # All set, now let's create the avatar!
        self.__handleCreateAvatar()

    def __handleCreateAvatar(self):
        dna = ToonDNA()
        dna.makeFromNetString(self.avDNA)
        colorString = TTLocalizer.NumToColor[dna.headColor]
        animalType = TTLocalizer.AnimalToSpecies[dna.getAnimal()]
        name = ' '.join((colorString, animalType))
        toonFields = {'setName': (name,),
                      'WishNameState': ('OPEN',),
                      'WishName': ('',),
                      'setDNAString': (self.avDNA,),
                      'setDISLid': (self.sender,)}

        self.loginManager.air.dbInterface.createObject(self.loginManager.air.dbId,
                                                       self.loginManager.air.dclassesByName['DistributedToonUD'],
                                                       toonFields, self.__handleToonCreated)

    def __handleToonCreated(self, avId):
        if not avId:
            # The database was unable to create a new avatar object! Close the connection.
            self._handleCloseConnection('Database failed to create the new avatar object!')
            return

        # We can now store the avatar.
        self.avId = avId
        self.__handleStoreAvatar()

    def __handleStoreAvatar(self):
        self.avList[self.avPosition] = self.avId
        self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.sender,
                                                       self.loginManager.air.dclassesByName['AstronAccountUD'],
                                                       {'ACCOUNT_AV_SET': self.avList},
                                                       {'ACCOUNT_AV_SET': self.account['ACCOUNT_AV_SET']},
                                                       self.__handleAvatarStored)

    def __handleAvatarStored(self, fields):
        if fields:
            # The new avatar was not associated with the account! Close the connection.
            self._handleCloseConnection('Database failed to associate the new avatar to your account!')
            return

        # Otherwise, we're done!
        self.loginManager.air.writeServerEvent('avatar-created', self.avId, self.sender, self.avPosition)
        self.loginManager.sendUpdateToAccountId(self.sender, 'createAvatarResponse', [self.avId])
        self._handleDone()


class SetNamePatternOperation(AvatarOperation):

    def __init__(self, loginManager, sender):
        AvatarOperation.__init__(self, loginManager, sender)
        self.setCallback(self.__handleRetrieveAvatar)
        self.avId = None
        self.pattern = None

    def start(self, avId, pattern):
        self.avId = avId
        self.pattern = pattern
        AvatarOperation.start(self)

    def __handleRetrieveAvatar(self):
        # Retrieves the avatar from the database.
        if self.avId and self.avId not in self.avList:
            # The avatar exists, but it's not an avatar that is
            # associated with this account. Close the connection.
            self._handleCloseConnection('Tried to name an avatar not in the account!')
            return

        # Query the database for the avatar. self.__handleAvatarRetrieved is
        # our callback which will be called upon queryObject's completion.
        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.avId,
                                                      self.__handleAvatarRetrieved)

    def __handleAvatarRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['DistributedToonUD']:
            # This dclass is not a valid avatar! Close the connection.
            self._handleCloseConnection('One of the account\'s avatars is invalid!')
            return

        if fields['WishNameState'][0] != 'OPEN':
            # This avatar's wish name state is not set
            # to a nameable state. Close the connection.
            self._handleCloseConnection('Avatar is not in a nameable state!')
            return

        # Otherwise, we can set the name:
        self.__handleSetName()

    def __handleSetName(self):
        parts = []
        for p, f in self.pattern:
            part = self.loginManager.nameGenerator.nameDictionary.get(p, ('', ''))[1]
            if f:
                part = part[:1].upper() + part[1:]
            else:
                part = part.lower()

            parts.append(part)

        parts[2] += parts.pop(3)
        while '' in parts:
            parts.remove('')

        name = ' '.join(parts)

        self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.avId,
                                                       self.loginManager.air.dclassesByName['DistributedToonUD'],
                                                       {'WishNameState': ('LOCKED',),
                                                        'WishName': ('',),
                                                        'setName': (name,)})

        self.loginManager.sendUpdateToAccountId(self.sender, 'namePatternAnswer', [self.avId, 1])
        self._handleDone()


class SetNameTypedOperation(AvatarOperation):

    def __init__(self, loginManager, sender):
        AvatarOperation.__init__(self, loginManager, sender)
        self.setCallback(self.__handleRetrieveAvatar)
        self.avId = None
        self.name = None

    def start(self, avId, name):
        self.avId = avId
        self.name = name
        if self.avId:
            AvatarOperation.start(self)
            return

        self.__handleJudgeName()

    def __handleRetrieveAvatar(self):
        # Retrieves the avatar from the database.
        if self.avId and self.avId not in self.avList:
            # The avatar exists, but it's not an avatar that is
            # associated with this account. Close the connection.
            self._handleCloseConnection('Tried to name an avatar not in the account!')
            return

        # Query the database for the avatar. self.__handleAvatarRetrieved is
        # our callback which will be called upon queryObject's completion.
        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.avId,
                                                      self.__handleAvatarRetrieved)

    def __handleAvatarRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['DistributedToonUD']:
            # This dclass is not a valid avatar! Close the connection.
            self._handleCloseConnection('One of the account\'s avatars is invalid!')
            return

        if fields['WishNameState'][0] != 'OPEN':
            # This avatar's wish name state is not set
            # to a nameable state. Close the connection.
            self._handleCloseConnection('Avatar is not in a nameable state!')
            return

        # Now we can move on to the judging!
        self.__handleJudgeName()

    def __handleJudgeName(self):
        # The server approves typed names itself (see NameJudge): 2 = accepted, 0 = rejected. (1 would mean "waiting for a person to review
        # it", and nothing here reviews names, so it is not used.)
        # Whatever goes wrong while judging, the player gets an answer (a rejection) and the UberDOG keeps running: an exception here would stop
        # the UberDOG, and the container restarts everything when that happens.
        name, problem = NameJudge.decide(self.name)
        status = 0 if problem else 2
        try:
            self.loginManager.air.writeServerEvent('typed-name', self.avId, self.sender, '%s|%s' % (name, problem or 'accepted'))
            if not problem and self.avId:
                NameJudge.rememberName(name)
                self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.avId,
                                                               self.loginManager.air.dclassesByName['DistributedToonUD'],
                                                               {'WishNameState': ('LOCKED',),
                                                                'WishName': ('',),
                                                                'setName': (name,)})
        except Exception:
            NameJudge.notify.warning('could not record a typed name: ' + traceback.format_exc())
            status = 0

        self.loginManager.sendUpdateToAccountId(self.sender, 'nameTypedResponse', [self.avId, status])
        self._handleDone()


class AcknowledgeNameOperation(AvatarOperation):

    def __init__(self, loginManager, sender):
        AvatarOperation.__init__(self, loginManager, sender)
        self.setCallback(self.__handleGetTargetAvatar)
        self.avId = None
        self._verifiedActive = False
        self._verifyingActive = False
        self._verifyTaskName = None

    def start(self, avId):
        self.avId = avId
        AvatarOperation.start(self)

    def __handleGetTargetAvatar(self):
        # Make sure that the target avatar is part of the account:
        if self.avId not in self.avList:
            # The sender tried to acknowledge name on an avatar not on the account!
            # Close the connection.
            self._handleCloseConnection('Tried to acknowledge name on an avatar not in the account!')
            return

        # We can now query the database for the avatar. self.__handleAvatarRetrieved is the
        # callback which will be called upon the completion of queryObject.
        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.avId,
                                                      self.__handleAvatarRetrieved)

    def __handleAvatarRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['DistributedToonUD']:
            return

        wishNameState = fields['WishNameState'][0]
        wishName = fields['WishName'][0]
        name = fields['setName'][0]
        if wishNameState == 'APPROVED':
            wishNameState = 'LOCKED'
            name = wishName
            wishName = ''
        elif wishNameState == 'REJECTED':
            wishNameState = 'OPEN'
            wishName = ''
        else:
            return

        self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.avId,
                                                       self.loginManager.air.dclassesByName['DistributedToonUD'],
                                                       {'WishNameState': (wishNameState,),
                                                        'WishName': (wishName,),
                                                        'setName': (name,)},
                                                       {'WishNameState': fields['WishNameState'],
                                                        'WishName': fields['WishName'],
                                                        'setName': fields['setName']})

        self.loginManager.sendUpdateToAccountId(self.sender, 'acknowledgeAvatarNameResponse', [])
        self._handleDone()


class MakeoverOperation(AvatarOperation):
    """A toon on the account gets a new look from Make-a-Toon (see toontown.makeatoon.Makeover), paid with its jellybeans: the jar first,
    then the bank. With newName, its name goes back to "not named yet", and the client then names it the usual way."""

    def __init__(self, loginManager, sender):
        AvatarOperation.__init__(self, loginManager, sender)
        self.setCallback(self.__handleRetrieveAvatar)
        self.avId = None
        self.dna = None
        self.newName = 0

    def start(self, avId, dna, newName):
        self.avId = avId
        self.dna = dna
        self.newName = newName
        AvatarOperation.start(self)

    def __answer(self, result):
        self.loginManager.sendUpdateToAccountId(self.sender, 'makeoverResponse', [self.avId, result])
        self._handleDone()

    def __handleRetrieveAvatar(self):
        if not self.avId or self.avId not in self.avList:
            self._handleCloseConnection('Tried to make over an avatar not in the account!')
            return

        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.avId, self.__handleAvatarRetrieved)

    def __handleAvatarRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['DistributedToonUD']:
            self._handleCloseConnection('One of the account\'s avatars is invalid!')
            return

        try:
            oldDna = fields['setDNAString'][0]
            problem = Makeover.problem(oldDna, self.dna)
            if problem:
                self.loginManager.notify.warning('makeover of %s refused: %s' % (self.avId, problem))
                self.__answer(Makeover.NOT_ALLOWED)
                return

            cost = Makeover.cost()
            money = fields.get('setMoney', (0,))[0]
            bank = fields.get('setBankMoney', (0,))[0]
            if money + bank < cost:
                self.__answer(Makeover.NOT_ENOUGH_BEANS)
                return

            fromJar = min(money, cost)
            newFields = {'setDNAString': (self.dna,),
                         'setMoney': (money - fromJar,),
                         'setBankMoney': (bank - (cost - fromJar),)}
            # only if nothing changed since we looked, so beans can't be spent twice
            oldFields = {'setDNAString': (oldDna,),
                         'setMoney': (money,),
                         'setBankMoney': (bank,)}
            oldTops = fields.get('setClothesTopsList', ([],))[0]
            oldBottoms = fields.get('setClothesBottomsList', ([],))[0]
            tops, bottoms = Makeover.preserveClothes(oldDna, self.dna, oldTops, oldBottoms)
            # Save the old outfit with the new look and payment, or not at all.
            for field, before, after in (('setClothesTopsList', oldTops, tops),
                                         ('setClothesBottomsList', oldBottoms, bottoms)):
                if list(before) != after:
                    newFields[field] = (after,)
                    oldFields[field] = (before,)
            if self.newName:
                newFields['WishNameState'] = ('OPEN',)
                newFields['WishName'] = ('',)
                # updateObject refuses a save whose old and new values name different fields, so the name state is compared too
                oldFields['WishNameState'] = (fields['WishNameState'][0],)
                oldFields['WishName'] = (fields['WishName'][0],)

            self.cost = cost
            self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.avId,
                                                           self.loginManager.air.dclassesByName['DistributedToonUD'],
                                                           newFields, oldFields, self.__handleUpdated)
        except Exception:
            self.loginManager.notify.warning('makeover of %s failed: %s' % (self.avId, traceback.format_exc()))
            self.__answer(Makeover.FAILED)

    def __handleUpdated(self, fields):
        if fields:
            # something changed under us (the toon spent beans somewhere): nothing was saved, let the player try again
            self.__answer(Makeover.FAILED)
            return

        self.loginManager.air.writeServerEvent('makeover', self.avId, self.sender, '%d|%d' % (self.cost, self.newName))
        self.__answer(Makeover.OK)


class RemoveAvatarOperation(GetAvatarsOperation):

    def __init__(self, loginManager, sender):
        GetAvatarsOperation.__init__(self, loginManager, sender)
        self.setCallback(self.__handleRemoveAvatar)
        self.avId = None

    def start(self, avId):
        self.avId = avId
        GetAvatarsOperation.start(self)

    def __handleRemoveAvatar(self):
        # Make sure that the target avatar is part of the account:
        if self.avId not in self.avList:
            # The sender tried to remove an avatar not on the account! Close the connection.
            self._handleCloseConnection('Tried to remove an avatar not on the account!')
            return

        index = self.avList.index(self.avId)
        self.avList[index] = 0
        avatarsRemoved = list(self.account.get('ACCOUNT_AV_SET_DEL', []))
        avatarsRemoved.append([self.avId, int(time.time())])
        estateId = self.account.get('ESTATE_ID', 0)
        if estateId != 0:
            self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, estateId,
                                                           self.loginManager.air.dclassesByName['DistributedEstateAI'],
                                                           {'setSlot%sToonId' % index: [0],
                                                            'setSlot%sItems' % index: [[]]})

        self.loginManager.air.dbInterface.updateObject(self.loginManager.air.dbId, self.sender,
                                                       self.loginManager.air.dclassesByName['AstronAccountUD'],
                                                       {'ACCOUNT_AV_SET': self.avList,
                                                        'ACCOUNT_AV_SET_DEL': avatarsRemoved},
                                                       {'ACCOUNT_AV_SET': self.account['ACCOUNT_AV_SET'],
                                                        'ACCOUNT_AV_SET_DEL': self.account['ACCOUNT_AV_SET_DEL']},
                                                       self.__handleAvatarRemoved)

    def __handleAvatarRemoved(self, fields):
        if fields:
            # The avatar was unable to be removed from the account! Close the account.
            self._handleCloseConnection('Database failed to mark the avatar as removed!')
            return

        self._handleQueryAvatars()


class LoadAvatarOperation(AvatarOperation):

    def __init__(self, loginManager, sender):
        AvatarOperation.__init__(self, loginManager, sender)
        self.setCallback(self.__handleGetTargetAvatar)
        self.avId = None
        self._verifiedActive = False
        self._verifyingActive = False
        self._verifyTaskName = None

    def start(self, avId):
        self.avId = avId
        AvatarOperation.start(self)

    def __handleGetTargetAvatar(self):
        if self.avId not in self.avList:
            return

        self.loginManager.air.dbInterface.queryObject(self.loginManager.air.dbId, self.avId,
                                                      self.__handleAvatarRetrieved)

    def __handleAvatarRetrieved(self, dclass, fields):
        if dclass != self.loginManager.air.dclassesByName['DistributedToonUD']:
            return

        self.avatar = fields
        if (self.avId in self.loginManager.disconnectedAvatars
                or self.avId in self.loginManager.avatarSessionTokens):
            self.__verifyActiveAvatar()
        else:
            self._verifiedActive = False
            self.__handleSetAvatar()

    def __verifyActiveAvatar(self):
        self._verifiedActive = False
        self._verifyingActive = True
        self._verifyTaskName = 'verify-active-av-%d-%d' % (self.sender, self.avId)
        self.loginManager.air.getActivated(self.avId, self.__handleVerifyActive)
        taskMgr.doMethodLater(3.0, self.__handleVerifyActiveTimeout, self._verifyTaskName)    # a slow StateServer reply must not look like a stale avatar

    def __stopVerifyActiveAvatar(self):
        self._verifyingActive = False
        if self._verifyTaskName:
            taskMgr.remove(self._verifyTaskName)
            self._verifyTaskName = None

    def __handleVerifyActive(self, doId, activated):
        if not self._verifyingActive:
            return
        self.__stopVerifyActiveAvatar()
        if activated:
            self._verifiedActive = True
            self.__handleSetAvatar()
        else:
            self.loginManager.notify.warning('Avatar %s was marked active/ghosted but is not activated on DBSS; clearing stale state.' % self.avId)
            self.loginManager.cancelGhostedAvatar(self.avId)
            self.loginManager.avatarSessionTokens.pop(self.avId, None)
            self.loginManager.avId2districtId.pop(self.avId, None)
            self._verifiedActive = False
            self.__handleSetAvatar()

    def __handleVerifyActiveTimeout(self, task):
        if not self._verifyingActive:
            return task.done
        self.__stopVerifyActiveAvatar()
        self.loginManager.notify.warning('Avatar %s was marked active/ghosted but is absent from StateServer RAM; clearing stale state.' % self.avId)
        self.loginManager.cancelGhostedAvatar(self.avId)
        self.loginManager.avatarSessionTokens.pop(self.avId, None)
        self.loginManager.avId2districtId.pop(self.avId, None)
        self._verifiedActive = False
        self.__handleSetAvatar()
        return task.done

    def __handleSetAvatar(self):
        # Get the client channel.
        channel = self.loginManager.GetAccountConnectionChannel(self.sender)
        self.loginManager.cleanDisconnectAccounts.discard(self.sender)

        ghostedAvId = self.loginManager.account2ghostedAv.get(self.sender)
        if ghostedAvId and ghostedAvId != self.avId:
            self.loginManager.finalizeGhostedAvatar(ghostedAvId, graceTimedOut=False)

        isReconnecting = self._verifiedActive and (self.avId in self.loginManager.disconnectedAvatars)
        if isReconnecting:
            self.loginManager.cancelGhostedAvatar(self.avId)

        alreadyActive = self._verifiedActive

        # We will first assign a POST_REMOVE that will notify us if the
        # client disconnects unexpectedly so we can start the grace period.
        sessionToken = self.loginManager.allocateAvatarSession(self.avId)
        self.loginManager.avatarAccounts[self.avId] = self.sender
        almDclass = self.loginManager.dclass
        cleanupDatagram = almDclass.aiFormatUpdate(
            'handleAvatarConnectionLost',
            self.loginManager.doId,
            self.loginManager.doId,
            self.loginManager.air.ourChannel,
            [self.sender, self.avId, sessionToken],
        )
        datagram = PyDatagram()
        datagram.addServerHeader(channel, self.loginManager.air.ourChannel, CLIENTAGENT_ADD_POST_REMOVE)
        datagram.addUint16(cleanupDatagram.getLength())
        datagram.appendData(cleanupDatagram.getMessage())
        self.loginManager.air.send(datagram)

        # Get the avatar's "true" access (that is, the integer value that corresponds to the assigned string value).
        accessLevel = self.account.get('ACCESS_LEVEL', 'NO_ACCESS')
        accessLevel = OTPGlobals.AccessLevelName2Int.get(accessLevel, 0)

        if not alreadyActive:
            activationFields = {'setAccessLevel': (accessLevel,)}
            hoodsVisited = self.avatar.get('setHoodsVisited', ([],))[0]
            teleportAccess = list(self.avatar.get('setTeleportAccess', ([],))[0])
            # Include the unlock in the initial owner generate, before district arrival.
            if ToontownGlobals.OutdoorZone in hoodsVisited and ToontownGlobals.OutdoorZone not in teleportAccess:
                teleportAccess.append(ToontownGlobals.OutdoorZone)
                activationFields['setTeleportAccess'] = (teleportAccess,)
            self.loginManager.air.sendActivate(self.avId, 0, 0, self.loginManager.air.dclassesByName['DistributedToonUD'],
                                               activationFields)

        datagram = PyDatagram()
        datagram.addServerHeader(channel, self.loginManager.air.ourChannel, CLIENTAGENT_OPEN_CHANNEL)
        datagram.addChannel(self.loginManager.GetPuppetConnectionChannel(self.avId))
        self.loginManager.air.send(datagram)

        datagram = PyDatagram()
        datagram.addServerHeader(channel, self.loginManager.air.ourChannel, CLIENTAGENT_SET_CLIENT_ID)
        datagram.addChannel(self.sender << 32 | self.avId)  # accountId in high 32 bits, avatar in low.
        self.loginManager.air.send(datagram)

        self.loginManager.grantOwnerWhenActive(
            self.avId, channel, sessionToken, accessLevel,
            activationSent=not alreadyActive)

        self._handleDone()


class UnloadAvatarOperation(GameOperation):

    def __init__(self, loginManager, sender):
        GameOperation.__init__(self, loginManager, sender)
        self.avId = None

    def start(self, avId):
        self.avId = avId
        self.__handleUnloadAvatar()

    def __handleUnloadAvatar(self):
        self.loginManager.avatarSessionTokens.pop(self.avId, None)
        self.loginManager.avatarAccounts.pop(self.avId, None)
        self.loginManager.avId2districtId.pop(self.avId, None)
        channel = self.loginManager.GetAccountConnectionChannel(self.sender)

        datagram = PyDatagram()
        datagram.addServerHeader(channel, self.loginManager.air.ourChannel, CLIENTAGENT_CLEAR_POST_REMOVES)
        self.loginManager.air.send(datagram)

        datagram = PyDatagram()
        datagram.addServerHeader(channel, self.loginManager.air.ourChannel, CLIENTAGENT_CLOSE_CHANNEL)
        datagram.addChannel(self.loginManager.GetPuppetConnectionChannel(self.avId))
        self.loginManager.air.send(datagram)

        datagram = PyDatagram()
        datagram.addServerHeader(channel, self.loginManager.air.ourChannel, CLIENTAGENT_SET_CLIENT_ID)
        datagram.addChannel(self.sender << 32)  # accountId in high 32 bits, no avatar in low.
        self.loginManager.air.send(datagram)

        datagram = PyDatagram()
        datagram.addServerHeader(self.avId, channel, STATESERVER_OBJECT_DELETE_RAM)
        datagram.addUint32(self.avId)
        self.loginManager.air.send(datagram)

        self._handleDone()


class AstronLoginManagerUD(DistributedObjectGlobalUD):
    notify = DirectNotifyGlobal.directNotify.newCategory('AstronLoginManagerUD')

    def __init__(self, air):
        DistributedObjectGlobalUD.__init__(self, air)
        self.nameGenerator = None
        self.accountDb = None
        self.sender2loginOperation = {}
        self.account2operation = {}
        self.disconnectedAvatars = {}
        self.account2ghostedAv = {}
        self.cleanDisconnectAccounts = set()
        self.avatarSessionTokens = {}
        self.avatarAccounts = {}
        self.avId2districtId = {}
        self._nextSessionToken = 0
        self.gracePeriod = simbase.config.GetFloat('disconnect-grace-period', 900.0)
        self.orphanSweepInterval = simbase.config.GetFloat('avatar-orphan-sweep-interval', 60.0)
        self.orphanSweepTimeout = simbase.config.GetFloat('avatar-orphan-sweep-timeout', 10.0)

    def announceGenerate(self):
        DistributedObjectGlobalUD.announceGenerate(self)

        # This is for processing name patterns.
        self.nameGenerator = NameGenerator()

        # Instantiate the account database backend.
        # TODO: In the future, add more database interfaces & make this configurable.
        self.accountDb = DeveloperAccountDB(self)

        if self.orphanSweepInterval > 0:
            taskMgr.doMethodLater(self.orphanSweepInterval, self._sweepOrphanedAvatarsTask, 'avatar-orphan-sweep')

    def delete(self):
        taskMgr.remove('avatar-orphan-sweep')
        for avId in list(self.avatarAccounts.keys()):
            taskMgr.remove('orphan-probe-timeout-%d' % avId)
        DistributedObjectGlobalUD.delete(self)

    def closeConnection(self, connectionId, reason='', forOperations=False, isAccount=False, code=122):
        if forOperations:
            if isAccount:
                # Closes the account for duplicate operations.
                operation = self.account2operation.get(connectionId)
                if not operation:
                    self.notify.warning('Tried to close account %s for duplicate operations, but none exist!' % connectionId)
                    return
            else:
                # Closes the connection for duplicate operations.
                operation = self.sender2loginOperation.get(connectionId)
                if not operation:
                    self.notify.warning('Tried to close connection %s for duplicate operations, but none exist!' % connectionId)
                    return

        # Sends CLIENTAGENT_EJECT to the given connectionId with the given reason.
        datagram = PyDatagram()
        if isAccount:
            # Closes the account's connection.
            datagram.addServerHeader(self.GetAccountConnectionChannel(connectionId), self.air.ourChannel, CLIENTAGENT_EJECT)
        else:
            datagram.addServerHeader(connectionId, self.air.ourChannel, CLIENTAGENT_EJECT)
        datagram.addUint32(code)
        if forOperations and not reason:
            datagram.addString('An operation is already running: %s' % operation.__class__.__name__)
        else:
            datagram.addString(reason if reason else 'No reason specified.')
        self.air.send(datagram)

    def runLoginOperation(self, playToken):
        # Runs a login operation on the sender. First, get the sender:
        sender = self.air.getMsgSender()

        # Is the sender already logged in?
        if sender >> 32:
            self.closeConnection(sender, reason='This account is already logged in.')
            return

        # Is the sender already logging in?
        if sender in list(self.sender2loginOperation.keys()):
            self.closeConnection(sender, forOperations=True)
            return

        # Run the login operation:
        newLoginOperation = LoginOperation(self, sender)
        self.sender2loginOperation[sender] = newLoginOperation
        newLoginOperation.start(playToken)

    def runGameOperation(self, operationType, *args):
        # Runs a game operation on the sender. First, get the sender:
        sender = self.air.getAccountIdFromSender()
        if not sender:
            # Sender doesn't exist; not logged in.
            self.closeConnection(sender, reason='Client is not logged in.', isAccount=True)
            return

        if sender in self.account2operation:
            # Sender is already currently running a game operation.
            self.closeConnection(sender, forOperations=True, isAccount=True)
            return

        # Run the game operation:
        newOperation = operationType(self, sender)
        self.account2operation[sender] = newOperation
        newOperation.start(*args)

    def requestLogin(self, playToken):
        # Someone wants to log in to the game; run a LoginOperation:
        self.runLoginOperation(playToken)

    def requestAvatarList(self):
        # Someone wants their avatar list; run a GetAvatarsOperation:
        self.runGameOperation(GetAvatarsOperation)

    def createAvatar(self, avDNA, avPosition):
        # Someone wants to create a new avatar; run a CreateAvatarOperation:
        self.runGameOperation(CreateAvatarOperation, avDNA, avPosition)

    def setNamePattern(self, avId, p1, f1, p2, f2, p3, f3, p4, f4):
        # Someone wants to use a pattern name; run a SetNamePatternOperation:
        self.runGameOperation(SetNamePatternOperation, avId, [(p1, f1), (p2, f2),
                                                              (p3, f3), (p4, f4)])

    def setNameTyped(self, avId, name):
        # Someone has typed a name; run a SetNameTypedOperation:
        self.runGameOperation(SetNameTypedOperation, avId, name)

    def acknowledgeAvatarName(self, avId):
        # Someone has acknowledged their name; run an AcknowledgeNameOperation:
        self.runGameOperation(AcknowledgeNameOperation, avId)

    def requestRemoveAvatar(self, avId):
        # Someone is requesting to have an avatar removed; run a RemoveAvatarOperation:
        self.runGameOperation(RemoveAvatarOperation, avId)

    def requestMakeover(self, avId, dna, newName):
        # Someone wants a new look for one of their toons; run a MakeoverOperation:
        self.runGameOperation(MakeoverOperation, avId, dna, newName)

    def requestPlayAvatar(self, avId):
        # Someone is requesting to play on an avatar.
        # First, let's get the sender's avId & accId:
        currentAvId = self.air.getAvatarIdFromSender()
        accId = self.air.getAccountIdFromSender()
        if currentAvId and avId:
            # An avatar has already been chosen!
            self.closeConnection(accId, reason='An avatar is already chosen!', isAccount=True)
            return
        elif not currentAvId and not avId:
            # I don't think we need to do anything extra here
            return

        if avId:
            # If the avId is not a NoneType, that means the client wants
            # to load an avatar; run a LoadAvatarOperation.
            self.runGameOperation(LoadAvatarOperation, avId)
        else:
            # Otherwise, the client wants to unload the avatar; run an UnloadAvatarOperation.
            self.runGameOperation(UnloadAvatarOperation, currentAvId)

    def grantOwnerWhenActive(self, avId, channel, token, accessLevel, activationSent=False):
        """Session bookkeeping can outlive an object deleted by an instance or
        logout. Ask DBSS, and wait for real activation before granting ownership."""
        state = {'activationSent': activationSent, 'attempts': 0}

        def current():
            return self.avatarSessionTokens.get(avId) == token and avId not in self.disconnectedAvatars

        def check(task=None):
            if current():
                self.air.getActivated(avId, ready)
            if task is not None:
                return task.done

        def ready(objectId, active):
            if objectId != avId or not current():
                return
            if active:
                # Same-account browser replacement must also emit a new owner generate.
                self.air.setOwner(avId, 0)
                self.air.setOwner(avId, channel)
                self.sendAvatarDisconnectedState(avId, 0)
                return
            if not state['activationSent']:
                self.air.sendActivate(avId, 0, 0, self.air.dclassesByName['DistributedToonUD'],
                                      {'setAccessLevel': (accessLevel,)})
                state['activationSent'] = True
            state['attempts'] += 1
            if state['attempts'] >= 100:
                self.notify.warning('Avatar %s did not activate before owner grant' % avId)
                self.closeConnection(self.avatarAccounts.get(avId, 0),
                                     reason='Avatar activation timed out. Please sign in again.', isAccount=True)
                return
            taskMgr.doMethodLater(0.1, check, 'grant-owner-%d' % avId)

        check()

    def requestCleanDisconnect(self):
        accountId = self.air.getAccountIdFromSender()
        if accountId:
            self.cleanDisconnectAccounts.add(accountId)
            self.notify.info('Clean disconnect requested for account %s' % accountId)

    def sendAvatarDisconnectedState(self, avId, disconnected):
        avDclass = self.air.dclassesByName['DistributedToonUD']
        datagram = avDclass.aiFormatUpdate('setDisconnectedState', avId, avId, self.air.ourChannel, [disconnected])
        self.air.send(datagram)

    def sendAvatarGraceTimedOut(self, avId):
        avDclass = self.air.dclassesByName['DistributedToonUD']
        datagram = avDclass.aiFormatUpdate('setGraceTimedOut', avId, avId, self.air.ourChannel, [1])
        self.air.send(datagram)

    def cancelGhostedAvatar(self, avId):
        info = self.disconnectedAvatars.pop(avId, None)
        if not info:
            return
        taskMgr.remove(info['taskName'])
        accountId = info['accountId']
        if self.account2ghostedAv.get(accountId) == avId:
            del self.account2ghostedAv[accountId]

    def allocateAvatarSession(self, avId):
        self._nextSessionToken = (self._nextSessionToken + 1) & 0xffffffff
        if self._nextSessionToken == 0:
            self._nextSessionToken = 1
        self.avatarSessionTokens[avId] = self._nextSessionToken
        return self._nextSessionToken

    def setAvatarDistrict(self, avId, districtId):
        self.avId2districtId[avId] = districtId

    def handleDistrictDown(self, districtId):
        self.notify.warning('District %s went down; cleaning up active avatars and disconnecting clients.' % districtId)
        affectedAvIds = [
            avId for avId in (
                set(self.avId2districtId.keys())
                | set(self.avatarSessionTokens.keys())
                | set(self.disconnectedAvatars.keys())
            )
            if self.avId2districtId.get(avId) == districtId
        ]
        for avId in affectedAvIds:
            self.cancelGhostedAvatar(avId)
            self.avatarSessionTokens.pop(avId, None)
            self.avId2districtId.pop(avId, None)
            taskMgr.remove('orphan-probe-timeout-%d' % avId)
            accountId = self.avatarAccounts.pop(avId, None)
            if accountId:
                channel = self.GetAccountConnectionChannel(accountId)
            else:
                channel = self.air.ourChannel
            cleanupDatagram = PyDatagram()
            cleanupDatagram.addServerHeader(avId, channel, STATESERVER_OBJECT_DELETE_RAM)
            cleanupDatagram.addUint32(avId)
            self.air.send(cleanupDatagram)
            if accountId:
                self.closeConnection(accountId, reason='The district you were playing on has been reset.', isAccount=True, code=153)

    def unloadAvatarFromServer(self, accountId, avId, graceTimedOut=False):
        self.avatarSessionTokens.pop(avId, None)
        self.avatarAccounts.pop(avId, None)
        self.avId2districtId.pop(avId, None)
        taskMgr.remove('orphan-probe-timeout-%d' % avId)
        if graceTimedOut:
            self.sendAvatarGraceTimedOut(avId)
        channel = self.GetAccountConnectionChannel(accountId)
        cleanupDatagram = PyDatagram()
        cleanupDatagram.addServerHeader(avId, channel, STATESERVER_OBJECT_DELETE_RAM)
        cleanupDatagram.addUint32(avId)
        self.air.send(cleanupDatagram)

    def sweepOrphanedAvatars(self):
        for avId, accountId in list(self.avatarAccounts.items()):
            if avId in self.disconnectedAvatars:
                continue
            token = self.avatarSessionTokens.get(avId)
            if not token:
                continue
            probeTaskName = 'orphan-probe-timeout-%d' % avId
            taskMgr.remove(probeTaskName)

            def _onAlive(*_args, taskName=probeTaskName):
                taskMgr.remove(taskName)

            def _onTimeout(task, av=avId, acc=accountId, tok=token):
                if (av not in self.disconnectedAvatars
                        and self.avatarSessionTokens.get(av) == tok
                        and self.avatarAccounts.get(av) == acc):
                    self.notify.warning('Unloading orphaned avatar %d (account %d) with no live client' % (av, acc))
                    self.unloadAvatarFromServer(acc, av, graceTimedOut=False)
                return task.done

            taskMgr.doMethodLater(self.orphanSweepTimeout, _onTimeout, probeTaskName)
            channel = self.GetAccountConnectionChannel(accountId)
            self.air.getNetworkAddress(channel, _onAlive)

    def _sweepOrphanedAvatarsTask(self, task):
        self.sweepOrphanedAvatars()
        return task.again

    def finalizeGhostedAvatar(self, avId, graceTimedOut=False):
        info = self.disconnectedAvatars.pop(avId, None)
        if not info:
            return
        taskMgr.remove(info['taskName'])
        accountId = info['accountId']
        if self.account2ghostedAv.get(accountId) == avId:
            del self.account2ghostedAv[accountId]
        self.unloadAvatarFromServer(accountId, avId, graceTimedOut=graceTimedOut)

    def _handleGraceTimeout(self, avId, task):
        self.finalizeGhostedAvatar(avId, graceTimedOut=True)
        return task.done

    def handleAvatarConnectionLost(self, accountId, avId, sessionToken):
        if self.avatarSessionTokens.get(avId) != sessionToken:
            return
        if accountId in self.cleanDisconnectAccounts:
            self.cleanDisconnectAccounts.discard(accountId)
            self.notify.info('Clean disconnect unloading avatar %s' % avId)
            self.unloadAvatarFromServer(accountId, avId, graceTimedOut=False)
            return
        if avId in self.disconnectedAvatars:
            return
        taskName = 'avatar-grace-timeout-%d' % avId
        self.disconnectedAvatars[avId] = {
            'accountId': accountId,
            'taskName': taskName,
            'timestamp': time.time(),
        }
        self.account2ghostedAv[accountId] = avId
        self.air.setOwner(avId, 0)
        self.sendAvatarDisconnectedState(avId, 1)
        taskMgr.doMethodLater(self.gracePeriod, self._handleGraceTimeout, taskName, extraArgs=[avId], appendTask=True)
