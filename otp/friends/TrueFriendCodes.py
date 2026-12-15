import json
import os
import random
import time

try:
    import fcntl
except ImportError:          # not on Linux (a developer's PC): no locking, the districts only share a file in the server
    fcntl = None

# Letters and digits that cannot be mistaken for each other (no i, l, o, 0, 1).
ALPHABET = 'abcdefghjkmnpqrstuvwxyz23456789'
CODE_LENGTH = 6
LIFETIME = 48 * 3600            # a code works for two days (the game's own text says so)
MAX_ACTIVE = 3                  # codes one toon can have waiting at the same time
MAX_PER_DAY = 6                 # codes one toon can ask for in 24 hours
GUESS_WINDOW = 600              # seconds
MAX_GUESSES = 5                 # wrong codes one toon can try in that time before it is told "unknown" without looking
CLAIM_LEASE = 15.0              # seconds a pending redemption holds a code before another attempt can claim it


def normalize(text):
    """What was typed, without spaces, dashes or capitals: 'ABC-def' and 'abc def' are the same code."""
    return ''.join(c for c in str(text).lower() if c.isalnum())


def pretty(code):
    """The way a code is shown to the player: two groups of three."""
    return code[:3] + ' ' + code[3:]


class TrueFriendCodes:
    """The True Friend codes that are waiting to be typed in, kept in a file the three districts share.

    A code belongs to the toon that asked for it and works once, for two days. Nothing is kept about who types what except
    how many wrong codes each toon has tried lately, which slows down guessing."""

    def __init__(self, path, rng=None):
        self.path = path
        self.random = rng or random.SystemRandom()

    # ---- the file
    def __load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError('not a dict')
        except Exception:
            data = {}
        data.setdefault('codes', {})
        data.setdefault('issued', {})
        data.setdefault('tries', {})
        return data

    def __save(self, data):
        tmp = '%s.%d.tmp' % (self.path, os.getpid())
        with open(tmp, 'w') as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    def __transaction(self, work):
        """Run work(data) with the file locked against the other districts, then write the file back."""
        parent = os.path.dirname(self.path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        lockFile = open(self.path + '.lock', 'a')
        try:
            if fcntl:
                fcntl.flock(lockFile, fcntl.LOCK_EX)
            data = self.__load()
            result = work(data)
            self.__save(data)
            return result
        finally:
            if fcntl:
                try:
                    fcntl.flock(lockFile, fcntl.LOCK_UN)
                except Exception:
                    pass
            lockFile.close()

    @staticmethod
    def __forgetOld(data, now):
        for code in [c for c, entry in data['codes'].items() if now - entry['made'] >= LIFETIME]:
            del data['codes'][code]
        for entry in data['codes'].values():
            if entry.get('claimed') is not None and now - entry['claimed'] >= CLAIM_LEASE:
                entry.pop('claimed', None)
        for key in list(data['issued']):
            data['issued'][key] = [t for t in data['issued'][key] if now - t < 86400]
            if not data['issued'][key]:
                del data['issued'][key]
        for key in list(data['tries']):
            data['tries'][key] = [t for t in data['tries'][key] if now - t < GUESS_WINDOW]
            if not data['tries'][key]:
                del data['tries'][key]

    # ---- asking for a code
    def issue(self, avId, now=None):
        """A new code for this toon, or None if it has too many waiting or has asked for too many today."""
        now = time.time() if now is None else now

        def work(data):
            self.__forgetOld(data, now)
            if sum(1 for entry in data['codes'].values() if entry['owner'] == avId) >= MAX_ACTIVE:
                return None
            if len(data['issued'].get(str(avId), ())) >= MAX_PER_DAY:
                return None
            while True:
                code = ''.join(self.random.choice(ALPHABET) for i in range(CODE_LENGTH))
                if code not in data['codes']:
                    break
            data['codes'][code] = {'owner': avId, 'made': now}
            data['issued'].setdefault(str(avId), []).append(now)
            return code
        return self.__transaction(work)

    # ---- typing one in
    def lookup(self, text, avId, now=None):
        """Who a typed code belongs to: (True, ownerId), or (False, 0) if it is unknown, expired or the toon has guessed too
        often lately. A wrong code counts against the toon. The code is not used up here (see use)."""
        now = time.time() if now is None else now
        code = normalize(text)

        def work(data):
            self.__forgetOld(data, now)
            tries = data['tries'].setdefault(str(avId), [])
            if len(tries) >= MAX_GUESSES:
                return (False, 0)
            entry = data['codes'].get(code) if len(code) == CODE_LENGTH else None
            if entry is None:
                tries.append(now)
                return (False, 0)
            if not tries:
                del data['tries'][str(avId)]
            return (True, entry['owner'])
        return self.__transaction(work)

    def claim(self, text, avId, now=None):
        """Atomically look up and reserve a code for redemption. Returns (True, ownerId) on success, or (False, 0) if
        unknown, expired, already claimed, or rate-limited. Does not burn the code until commit() is called."""
        now = time.time() if now is None else now
        code = normalize(text)

        def work(data):
            self.__forgetOld(data, now)
            tries = data['tries'].setdefault(str(avId), [])
            if len(tries) >= MAX_GUESSES:
                return (False, 0)
            entry = data['codes'].get(code) if len(code) == CODE_LENGTH else None
            if entry is None:
                tries.append(now)
                return (False, 0)
            if not tries:
                del data['tries'][str(avId)]
            if entry.get('claimed') is not None:
                return (False, 0)
            entry['claimed'] = now
            return (True, entry['owner'])
        return self.__transaction(work)

    def commit(self, text):
        """Burn a claimed code once the friendship succeeds."""
        return self.use(text)

    def release(self, text):
        """Release a claimed code without burning it when redemption fails before completion."""
        code = normalize(text)

        def work(data):
            entry = data['codes'].get(code)
            if entry is not None:
                return entry.pop('claimed', None) is not None
            return False
        return self.__transaction(work)

    def use(self, text):
        """Burn a code (it works once)."""
        code = normalize(text)

        def work(data):
            return data['codes'].pop(code, None) is not None
        return self.__transaction(work)

    def waiting(self, avId, now=None):
        """How many codes this toon has waiting (for the tests and the log)."""
        now = time.time() if now is None else now

        def work(data):
            self.__forgetOld(data, now)
            return sum(1 for entry in data['codes'].values() if entry['owner'] == avId)
        return self.__transaction(work)
