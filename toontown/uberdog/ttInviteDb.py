"""The invite table, kept in our party store (party_data/parties.json) instead of the original game's MySQL.

Rows come back like the original ttInvite table's: inviteId, partyId, guestId and statusId. The store keeps a toon's invites as
[inviteKey, partyId, status] under that toon's id, and each party's list of invitees beside the party, both of which are
maintained here. Invites saved before this existed load as they were."""
import datetime
from direct.directnotify import DirectNotifyGlobal
from toontown.parties import PartyGlobals, PartyStoreAI
from toontown.parties.PartyStoreAI import TIME_FORMAT

InviteStatus = PartyGlobals.InviteStatus


def inviteRow(guestId, invite):
    key, partyId, status = invite[0], invite[1], invite[2]
    return {'inviteId': int(key), 'partyId': int(partyId), 'guestId': int(guestId), 'statusId': status}


class ttInviteDb:
    notify = DirectNotifyGlobal.directNotify.newCategory('ttInviteDb')

    def __init__(self, *args, **kwargs):
        # (the original took the MySQL host, port, user, password and database name)
        self.sqlAvailable = True

    def reconnect(self):
        pass

    def disconnect(self):
        pass

    def getInvites(self, avatarId, isRetry=False):
        """Every invite the toon has been sent, for parties that still exist."""
        data = PartyStoreAI.read()
        return tuple(inviteRow(avatarId, i) for i in data['invites'].get(str(avatarId), []) if str(i[1]) in data['parties'])

    def getReplies(self, partyId, isRetry=False):
        """Every invite to the party, with each guest's answer."""
        data = PartyStoreAI.read()
        rows = []
        for guestId, invites in data['invites'].items():
            for invite in invites:
                if int(invite[1]) == int(partyId):
                    rows.append(inviteRow(guestId, invite))
        return tuple(rows)

    def getInviteesOfParty(self, partyId, isRetry=False):
        return tuple({'guestId': r['guestId']} for r in self.getReplies(partyId))

    def getOneInvite(self, inviteKey, isRetry=False):
        data = PartyStoreAI.read()
        for guestId, invites in data['invites'].items():
            for invite in invites:
                if int(invite[0]) == int(inviteKey):
                    return (inviteRow(guestId, invite),)
        return ()

    def putInvite(self, partyId, inviteeId, isRetry=False):
        with PartyStoreAI.transaction() as data:
            key = data['nextInviteKey']
            data['nextInviteKey'] += 1
            data['invites'].setdefault(str(inviteeId), []).append([key, int(partyId), InviteStatus.NotRead])
            party = data['parties'].get(str(int(partyId)))
            if party is not None and inviteeId not in party.setdefault('invitees', []):
                party['invitees'].append(inviteeId)

    def updateInvite(self, inviteKey, newStatus, isRetry=False):
        """Set the invite's answer. Returns the keys changed (empty if there is no such invite)."""
        changed = []
        with PartyStoreAI.transaction() as data:
            for invites in data['invites'].values():
                for invite in invites:
                    if int(invite[0]) == int(inviteKey):
                        invite[2] = newStatus
                        changed.append(int(inviteKey))
        return tuple(changed)

    def deleteInviteByParty(self, partyId, isRetry=False):
        with PartyStoreAI.transaction() as data:
            for guestId in list(data['invites']):
                data['invites'][guestId] = [i for i in data['invites'][guestId] if int(i[1]) != int(partyId)]
