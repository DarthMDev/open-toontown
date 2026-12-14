"""The party table, kept in our party store (party_data/parties.json) instead of the original game's MySQL.

The party UberDOG (DistributedPartyManagerUD) was written against a database of ttParty rows, so this class keeps the original
method names and hands back the same kind of rows: dictionaries with partyId, hostId, startTime and endTime (datetimes),
isPrivate, inviteTheme, activities and decorations (strings with one character per number, four numbers to an item), statusId.
Nothing about the saved parties changes: parties planned before this existed keep loading, and the store's own fields
(invitees, cost, ...) are left alone. The store is read and written under its file lock, so every district and this UberDOG
can use it at once."""
import datetime
import time
from direct.directnotify import DirectNotifyGlobal
from toontown.parties import PartyGlobals, PartyStoreAI
from toontown.parties.PartyStoreAI import TIME_FORMAT

PartyStatus = PartyGlobals.PartyStatus


def parseTime(text):
    return datetime.datetime.strptime(str(text), TIME_FORMAT)


def formatTime(value):
    if isinstance(value, datetime.datetime):
        return value.strftime(TIME_FORMAT)
    return str(value)


def _packNumbers(items):
    """[(a, b, c, d), ...] -> the string of characters the UberDOG unpacks four at a time."""
    return ''.join(chr(int(field)) for item in items for field in item)


def partyRow(partyId, party):
    """The party as a row of the original ttParty table."""
    start = parseTime(party['start'])
    created = party.get('created')
    return {'partyId': int(partyId),
            'hostId': party['hostId'],
            'startTime': start,
            'endTime': parseTime(party['end']),
            'isPrivate': int(bool(party.get('isPrivate', 0))),
            'inviteTheme': party.get('inviteTheme', 0),
            'activities': _packNumbers(party.get('activities', ())),
            'decorations': _packNumbers(party.get('decors', ())),
            'statusId': party.get('status', PartyStatus.Pending),
            'creationTime': parseTime(created) if created else start,
            'lastupdate': parseTime(party['updated']) if party.get('updated') else start}


class ttPartyDb:
    notify = DirectNotifyGlobal.directNotify.newCategory('ttPartyDb')

    def __init__(self, *args, **kwargs):
        # (the original took the MySQL host, port, user, password and database name)
        self.sqlAvailable = True

    def reconnect(self):
        pass

    def disconnect(self):
        pass

    # ---- reading ---------------------------------------------------------------------------------------------------
    def _rows(self, ids=None, hostId=None, status=None, sortedByStartTime=False):
        data = PartyStoreAI.read()
        rows = []
        for pid, party in data['parties'].items():
            if ids is not None and int(pid) not in ids:
                continue
            if hostId is not None and party['hostId'] != hostId:
                continue
            if status is not None and party.get('status') != status:
                continue
            try:
                rows.append(partyRow(pid, party))
            except Exception:
                self.notify.warning('party %s in the store could not be read, skipped' % pid)
        rows.sort(key=(lambda r: (r['startTime'], r['partyId'])) if sortedByStartTime else (lambda r: r['partyId']))
        return tuple(rows)

    def getParty(self, partyId, isRetry=False):
        return self._rows(ids={int(partyId)})

    def getPartiesOfHost(self, hostId, sortedByStartTime=False, isRetry=False):
        return self._rows(hostId=hostId, sortedByStartTime=sortedByStartTime)

    def getPartiesOfHostThatCanStart(self, hostId, isRetry=False):
        return self._rows(hostId=hostId, status=PartyStatus.CanStart)

    def getMultipleParties(self, partyIds, sortByStartTime=False, isRetry=False):
        if not partyIds:
            return ()
        return self._rows(ids={int(p) for p in partyIds}, sortedByStartTime=sortByStartTime)

    def _prioritized(self, rows, thresholdTime, limit, future, cancelled):
        threshold = parseTime(thresholdTime) if not isinstance(thresholdTime, datetime.datetime) else thresholdTime
        picked = [r for r in rows
                  if ((r['startTime'] >= threshold) if future else (r['startTime'] < threshold))
                  and ((r['statusId'] == PartyStatus.Cancelled) if cancelled else (r['statusId'] != PartyStatus.Cancelled))]
        picked.sort(key=lambda r: (r['startTime'], r['partyId']), reverse=not future)
        return tuple(picked[:int(limit)])

    def getPrioritizedParties(self, partyIds, thresholdTime, limit, future, cancelled, isRetry=False):
        if not partyIds:
            return ()
        return self._prioritized(self._rows(ids={int(p) for p in partyIds}), thresholdTime, limit, future, cancelled)

    def getHostPrioritizedParties(self, hostId, thresholdTime, limit, future, cancelled, isRetry=False):
        return self._prioritized(self._rows(hostId=hostId), thresholdTime, limit, future, cancelled)

    def getPartiesAvailableToStart(self, currentTime, isRetry=False):
        """(partyId, hostId) of the pending parties whose start time has come; they are marked CanStart as they are returned."""
        now = parseTime(currentTime) if not isinstance(currentTime, datetime.datetime) else currentTime
        found = []
        with PartyStoreAI.transaction() as data:
            for pid, party in data['parties'].items():
                if party.get('status') == PartyStatus.Pending and parseTime(party['start']) <= now:
                    party['status'] = PartyStatus.CanStart
                    party['updated'] = formatTime(datetime.datetime.now())
                    found.append({'partyId': int(pid), 'hostId': party['hostId']})
        return tuple(found)

    # ---- writing ---------------------------------------------------------------------------------------------------
    def putParty(self, hostId, startTime, endTime, isPrivate, inviteTheme, activities, decorations, status, isRetry=False):
        """Save a new party. False when the host already has as many pending parties as are allowed."""
        try:
            with PartyStoreAI.transaction() as data:
                pending = [p for p in data['parties'].values() if p['hostId'] == hostId and p.get('status') == PartyStatus.Pending]
                if len(pending) >= PartyGlobals.MaxHostedPartiesPerToon:
                    return False
                pid = str(data['nextPartyId'])
                data['nextPartyId'] += 1
                now = formatTime(datetime.datetime.now())
                data['parties'][pid] = {'hostId': hostId, 'start': formatTime(startTime), 'end': formatTime(endTime),
                                        'isPrivate': int(bool(isPrivate)), 'inviteTheme': inviteTheme,
                                        'activities': [list(a) for a in activities], 'decors': [list(d) for d in decorations],
                                        'status': status, 'invitees': [], 'created': now, 'updated': now}
            return True
        except Exception:
            self.notify.warning('putParty failed')
            return False

    def deleteParty(self, partyId, isRetry=False):
        with PartyStoreAI.transaction() as data:
            data['parties'].pop(str(int(partyId)), None)

    def _change(self, partyIds, **fields):
        ids = {str(int(p)) for p in partyIds}
        changed = []
        with PartyStoreAI.transaction() as data:
            for pid in ids:
                party = data['parties'].get(pid)
                if party is None:
                    continue
                party.update(fields)
                party['updated'] = formatTime(datetime.datetime.now())
                changed.append(pid)
        return tuple(changed)

    def changePrivate(self, partyId, newPrivateStatus, isRetry=False):
        return self._change([partyId], isPrivate=int(bool(newPrivateStatus)))

    def changePartyStatus(self, partyId, newPartyStatus, isRetry=False):
        return self._change([partyId], status=newPartyStatus)

    def changeMultiplePartiesStatus(self, partyIds, newPartyStatus, isRetry=False):
        if not partyIds:
            return ()
        return self._change(partyIds, status=newPartyStatus)

    def _forceStatus(self, oldStatus, newStatus, thresholdTime):
        """Every party now in oldStatus whose end time is before thresholdTime goes to newStatus; their (partyId, hostId) are returned."""
        threshold = parseTime(thresholdTime) if not isinstance(thresholdTime, datetime.datetime) else thresholdTime
        found = []
        with PartyStoreAI.transaction() as data:
            for pid, party in data['parties'].items():
                if party.get('status') == oldStatus and parseTime(party['end']) < threshold:
                    party['status'] = newStatus
                    party['updated'] = formatTime(datetime.datetime.now())
                    found.append({'partyId': int(pid), 'hostId': party['hostId']})
        return tuple(found)

    def forceFinishForStarted(self, thresholdTime, isRetry=False):
        return self._forceStatus(PartyStatus.Started, PartyStatus.Finished, thresholdTime)

    def forceNeverStartedForCanStart(self, thresholdTime, isRetry=False):
        return self._forceStatus(PartyStatus.CanStart, PartyStatus.NeverStarted, thresholdTime)
