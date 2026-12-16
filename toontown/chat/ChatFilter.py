"""The server's side of typed chat: clean the text, mask the bad words, slow down floods and mute repeat offenders.

The original game's servers did this for every typed message, and Toontown Infinite's ChatAgentUD does it too. In this fork the
clients may no longer send typed chat to anyone themselves: it goes to the UberDOG's ChatAgent (open chat) or ToonPresence
(whispers), and both ask this module what may be passed on. A modified client therefore cannot get a word past it.

Words caught are replaced with \\x07 characters (the clients show those as garbled words, see scrubTalk).
Every typed message is also written to the chat log (CHAT_LOG, one JSON line each: time, avatar id, open or whisper, who it
was whispered to, what was typed, what was shown, and whether it was passed on, caught by the filter, or dropped for a mute or a
flood). The older filter log keeps only the caught messages and mutes.
"""
import gzip
import json
import os
import re
import shutil
import time
import unicodedata
from collections import deque

from otp.chat import BadWords

MAX_LENGTH = 256
_PLAIN = {0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2013: '-', 0x2014: '-', 0x2026: '...', 0x00A0: ' '}
_CONTROL = re.compile('[\x00-\x1f\x7f]')       # includes \x01 \x02 (text formatting) and \x07 (the garble mark): a client may not send them
_SPACES = re.compile(' +')


def blockedMessage(seconds):
    if seconds > 0:
        minutes = max(1, (seconds + 59) // 60)
        return 'You have been muted for %d minute%s for using words that are not allowed.' % (minutes, '' if minutes == 1 else 's')
    return 'Slow down! You are chatting too fast.'


def sanitize(text):
    """Plain printable ASCII on one line, at most MAX_LENGTH long."""
    text = unicodedata.normalize('NFKD', str(text).translate(_PLAIN))
    text = ''.join(c for c in text if ord(c) < 127)
    text = _CONTROL.sub(' ', text)
    return _SPACES.sub(' ', text).strip()[:MAX_LENGTH]


def maskBadWords(text):
    """(text with every caught word replaced by \\x07 characters, how many words were caught)."""
    words = text.split(' ')
    bad = BadWords.badWordIndexes(words)
    if not bad:
        return text, 0
    return ' '.join('\x07' * len(w) if i in bad else w for i, w in enumerate(words)), len(bad)


class ChatPolicy:
    FLOOD_MESSAGES = 6               # more than this many messages ...
    FLOOD_SECONDS = 6.0              # ... in this many seconds are dropped
    STRIKE_WINDOW = 600.0            # a toon that says caught words STRIKES_TO_MUTE times in this time is muted
    STRIKES_TO_MUTE = 3
    MUTE_SECONDS = 300               # 5 minutes, doubling each time it happens again (up to 6 hours)
    MUTE_MAX = 6 * 3600
    LOG_FILE = os.environ.get('CHAT_FILTER_LOG', '/ot/data/logs/chat-filter.log')
    LOG_MAX = 5 * 1024 * 1024
    CHAT_LOG_FILE = os.environ.get('CHAT_LOG', '/ot/data/logs/chat.log')
    CHAT_LOG_MAX = 10 * 1024 * 1024  # then it is compressed into the archive folder next to it (chat-archive/chat-<time>.log.gz), never deleted

    def __init__(self, logFile=None, chatLogFile=None):
        self.logFile = logFile if logFile is not None else self.LOG_FILE
        self.chatLogFile = chatLogFile if chatLogFile is not None else self.CHAT_LOG_FILE
        self.recent = {}             # avId -> times of its latest messages
        self.strikes = {}            # avId -> times of its latest caught messages
        self.mutedUntil = {}         # avId -> when its mute ends
        self.muteLevel = {}          # avId -> how many times it has been muted

    def check(self, avId, text, kind='open', toAvId=0, now=None):
        """Decide about one typed message. Returns (allowed, text to pass on, seconds).
        Not allowed with seconds > 0: the toon is muted for that long. Not allowed with 0: too fast, or nothing left to say."""
        now = time.time() if now is None else now
        until = self.mutedUntil.get(avId, 0.0)
        if until > now:
            self.__logChat('muted', avId, kind, toAvId, sanitize(text), '')
            return False, '', int(until - now) + 1
        times = self.recent.setdefault(avId, deque())
        while times and now - times[0] > self.FLOOD_SECONDS:
            times.popleft()
        if len(times) >= self.FLOOD_MESSAGES:
            self.__logChat('flood', avId, kind, toAvId, sanitize(text), '')
            return False, '', 0
        times.append(now)
        clean = sanitize(text)
        if not clean:
            return False, '', 0
        masked, caught = maskBadWords(clean)
        self.__logChat('caught' if caught else 'ok', avId, kind, toAvId, clean, masked)
        if caught:
            self.__log('caught', avId, kind, toAvId, clean, masked)
            hits = self.strikes.setdefault(avId, deque())
            hits.append(now)
            while hits and now - hits[0] > self.STRIKE_WINDOW:
                hits.popleft()
            if len(hits) >= self.STRIKES_TO_MUTE:
                level = self.muteLevel.get(avId, 0)
                seconds = min(self.MUTE_SECONDS * (2 ** level), self.MUTE_MAX)
                self.muteLevel[avId] = level + 1
                self.mutedUntil[avId] = now + seconds
                hits.clear()
                self.__log('muted', avId, kind, toAvId, '', '', seconds)
        if len(self.recent) > 2000:                    # forget toons that have been quiet for a while
            for a in [a for a, t in self.recent.items() if not t or now - t[-1] > 3600.0]:
                self.recent.pop(a, None)
                self.strikes.pop(a, None)
        return True, masked, 0

    def unmute(self, avId):
        self.mutedUntil.pop(avId, None)
        self.strikes.pop(avId, None)

    def __archiveChatLog(self, path):
        """Compress the full chat log into chat-archive/ beside it and start a new one. Old archives are kept."""
        folder = os.path.join(os.path.dirname(path), 'chat-archive')
        os.makedirs(folder, exist_ok=True)
        name = os.path.join(folder, 'chat-%s.log.gz' % time.strftime('%Y%m%d-%H%M%S', time.gmtime()))
        with open(path, 'rb') as src, gzip.open(name, 'wb') as dst:
            shutil.copyfileobj(src, dst)
        os.remove(path)

    def __logChat(self, status, avId, kind, toAvId, said, shown):
        """One line in the chat log for every typed message the filter sees. status: ok, caught (bad words masked),
        muted (dropped, the toon is muted) or flood (dropped, too fast)."""
        path = self.chatLogFile
        if not path or not said:
            return
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.exists(path) and os.path.getsize(path) > self.CHAT_LOG_MAX:
                self.__archiveChatLog(path)
            with open(path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({'time': int(time.time()), 'avId': avId, 'kind': kind, 'to': toAvId, 'status': status,
                                    'said': said, 'shown': shown.replace('\x07', '*')}) + '\n')
        except OSError:
            pass

    def __log(self, event, avId, kind, toAvId, original, masked, seconds=0):
        if not self.logFile:
            return
        try:
            os.makedirs(os.path.dirname(self.logFile), exist_ok=True)
            if os.path.exists(self.logFile) and os.path.getsize(self.logFile) > self.LOG_MAX:
                os.replace(self.logFile, self.logFile + '.1')
            with open(self.logFile, 'a', encoding='utf-8') as f:
                f.write(json.dumps({'time': int(time.time()), 'event': event, 'avId': avId, 'kind': kind, 'to': toAvId,
                                    'said': original, 'shown': masked.replace('\x07', '*'), 'muteSeconds': seconds}) + '\n')
        except OSError:
            pass


POLICY = ChatPolicy()
