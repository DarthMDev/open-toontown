"""A word filter for typed chat.

The original game's servers marked the bad words in every typed message and the clients garbled them. This fork has no such
server, so each receiving client (and the sender's chat box) checks the words itself. True friends may say words that are not on
the whitelist, but never anything this filter catches.

What it handles: capitals, accents and look-alike letters (a/@/4, i/1/!, o/0, s/$/5 ...), punctuation inside a word (f.u.c.k),
stretched letters (fuuuck), letters spaced apart (f u c k), a word split in two (fu ck), a word run into others (fuckyou), and
plurals and endings (-s, -ing, -ed, -er, -y). An allowlist keeps innocent words that merely contain a bad one (class, assist).
The lists are ROT13 so this file stays readable.
"""
import re
import unicodedata

# the browser's Python has no rot13 codec, so undo it by hand
_ROT13 = {}
for _i in range(26):
    _ROT13[ord('a') + _i] = chr(ord('a') + (_i + 13) % 26)
    _ROT13[ord('A') + _i] = chr(ord('A') + (_i + 13) % 26)


def _dec(words):
    return frozenset(w.translate(_ROT13) for w in words)

# bad wherever they appear inside a run of letters
_STRONG = _dec(['anmv', 'avtt', 'avttn', 'avttre', 'betnfz', 'cbea', 'chffl', 'cravf', 'encvfg', 'enturnq', 'ergneq', 'evzwbo', 'fuvg', 'fyhg', 'gbjryurnq', 'genaal', 'gjng', 'intvan', 'ivoengbe', 'jnaxre', 'jrgonpx', 'juber', 'juvgrcbjre', 'nefrubyr', 'nffubyr', 'obare', 'obyybpx', 'ohxxnxr', 'ohyyfuvg', 'onfgneq', 'orfgvnyvgl', 'ovgpu', 'ovngpu', 'oybjwbo', 'pbpxfhpx', 'phag', 'phzfubg', 'puvyqcbea', 'pyvgbevf', 'qlxr', 'qvcfuvg', 'qvpxurnq', 'qvyqb', 'shpx', 'sntt', 'snttbg', 'snttvg', 'tnatonat', 'ubefrfuvg', 'unaqwbo', 'uragnv', 'uvgyre', 'vaprfg', 'wnpxbss', 'wrexbss', 'wvmm', 'zbgureshpx', 'zbyrfg', 'znfgheong'])
# bad only as a whole word (they sit inside too many innocent words otherwise)
_EXACT = _dec(['ahqr', 'ahqrf', 'anxrq', 'avccyr', 'avccyrf', 'betl', 'cebfgvghgr', 'cnrqb', 'cnxv', 'crqb', 'cvff', 'cvffrq', 'dhrre', 'dhrref', 'encr', 'encrq', 'encvat', 'ergneqrq', 'fchax', 'fcnfgvp', 'fcrez', 'fcvp', 'fgsh', 'frk', 'frkgvat', 'frkhny', 'frkhnyyl', 'frkl', 'frzra', 'fuvgr', 'fxnax', 'fyhggl', 'gbffre', 'gubg', 'gvg', 'gvgf', 'ivetva', 'jgs', 'jrrq', 'nahf', 'nany', 'nefr', 'nff', 'obbo', 'obbof', 'oernfg', 'oernfgf', 'ornare', 'ovzob', 'pbaqbz', 'pbba', 'pbpnvar', 'pbpx', 'penc', 'phz', 'puvax', 'qnza', 'qnzavg', 'qnzzvg', 'qvpx', 'snc', 'snt', 'tbbx', 'tbqqnza', 'tgsb', 'tnl', 'tnlf', 'tnlybeq', 'ubbxre', 'ubeal', 'ubzb', 'ubzbf', 'urebva', 'urvy', 'vfvf', 'xlf', 'xvxr', 'xxx', 'yrfovna', 'yrfovnaf', 'yrm', 'yrmml', 'yrmob', 'znevwhnan', 'zrgu', 'zvys'])
# innocent words that contain a bad one
_ALLOW = _dec(['avttyr', 'chfflpng', 'cnff', 'cnffntr', 'cnffratre', 'cravfgbar', 'crnpbpx', 'favttre', 'favttrevat', 'fhffrk', 'fphagubecr', 'frkgba', 'furyy', 'furyysvfu', 'fuvgnxr', 'fuvvgnxr', 'nanybt', 'nanylfg', 'nanylfvf', 'nanylmr', 'nffbpvngr', 'nffher', 'nffhzr', 'nffnffva', 'nffrff', 'nffrg', 'nffvfg', 'nffvta', 'oenff', 'onff', 'pbpxarl', 'pbpxcvg', 'pbpxgnvy', 'pbpxngbb', 'pbzcnff', 'pnany', 'pnffrggr', 'pynff', 'pynffvp', 'qvpxraf', 'rffrk', 'rzonffl', 'tenff', 'tynff', 'unapbpx', 'unenff', 'unffyr', 'znff', 'znffvir'])

# phrases that are bad as a whole (each word alone is fine)
_PHRASES = [tuple(_dec(p.split())) if False else tuple(w.translate(_ROT13) for w in p.split()) for p in ['xvyy lbhefrys', 'xvyy hefrys', 'xvyy lbhe frys', 'unat lbhefrys', 'unat hefrys', 'tb qvr', 'pbzzvg fhvpvqr', 'arpx lbhefrys', 'fubbg lbhefrys']]

_SINGLE = {'0': 'o', '3': 'e', '4': 'a', '5': 's', '7': 't', '8': 'b', '9': 'g', '@': 'a', '$': 's', '+': 't', '|': 'i', '(': 'c',
           '\u0430': 'a', '\u0435': 'e', '\u043e': 'o', '\u0440': 'p', '\u0441': 'c', '\u0445': 'x', '\u0443': 'y', '\u0456': 'i'}
_SUFFIXES = ('', 's', 'es', 'ing', 'ed', 'er', 'ers', 'y', 'ier', 'iest', 'in', 'a', 'ah')
_NOT_LETTER = re.compile('[^a-z]')
_REPEAT = re.compile(r'(.)\1+')


def _variants(word):
    """The word as plain lower-case letters, once with 1 and ! read as i and once read as l (they are both used)."""
    word = unicodedata.normalize('NFKD', word.lower().strip(".,?!;:'\"()"))
    word = ''.join(c for c in word if not unicodedata.combining(c))
    word = ''.join(_SINGLE.get(c, c) for c in word)
    # a star or underscore may stand for a vowel (sh*t, f_ck)
    masks = [word]
    if '*' in word or '_' in word:
        masks = [word.replace('*', v).replace('_', v) for v in 'aeiou']
    out = []
    for word in masks:
        for amb in ('i', 'l'):
            w = word.replace('1', amb).replace('!', amb)
            w = _NOT_LETTER.sub('', w)
            if w and w not in out:
                out.append(w)
    return out


def _forms(w):
    yield w
    s = _REPEAT.sub(r'\1', w)
    if s != w:
        yield s
    # a letter stretched to two ("fuuck") is covered above; a word with its doubled letter kept ("shitt") is covered by suffix
    # stripping below


def _exact_hit(w):
    for suf in _SUFFIXES:
        if suf and not w.endswith(suf):
            continue
        base = w[:len(w) - len(suf)] if suf else w
        if len(base) < 2:
            continue
        if base in _EXACT or base in _STRONG:
            return True
        if len(base) > 2 and base[-1] == base[-2] and (base[:-1] in _EXACT or base[:-1] in _STRONG):
            return True      # shitting, fucker (doubled letter before the ending)
    return False


def _inside_hit(w):
    if len(w) < 4:
        return False
    for allow in _ALLOW:
        if allow in w:
            w = w.replace(allow, '#' * len(allow))      # innocent text cannot hide or make a bad word
    for bad in _STRONG:
        if bad in w:
            return True
    return False


def _test(w):
    for f in _forms(w):
        if _exact_hit(f) or _inside_hit(f):
            return True
    return False


def isBadWord(word):
    """True when one typed word (with its punctuation) is caught."""
    if not word or word[0] == '\x07':
        return False
    for w in _variants(word):
        if _test(w):
            return True
    return False


def badWordIndexes(words):
    """Positions in a list of words that belong to a caught word: the word itself, and runs of short pieces that spell one
    when put together ('f u c k', 'fu ck')."""
    bad = set()
    n = len(words)
    for i, word in enumerate(words):
        if isBadWord(word):
            bad.add(i)
    letters = [(_variants(w) or [''])[0] for w in words]
    for phrase in _PHRASES:
        size = len(phrase)
        for i in range(n - size + 1):
            if tuple(letters[i:i + size]) == phrase:
                bad.update(range(i, i + size))
    short = [re.sub(r'[^A-Za-z0-9@$!|+]', '', w) for w in words]
    for i in range(n):
        # letters spaced apart: a run of 1 or 2 letter pieces (3..8 pieces); only the smallest run that spells a word is marked
        j = i
        while j < n and j - i < 8 and 1 <= len(short[j]) <= 2:
            j += 1
            if j - i >= 3 and isBadWord(''.join(short[i:j])) and not isBadWord(''.join(short[i + 1:j])) and not isBadWord(''.join(short[i:j - 1])):
                bad.update(range(i, j))
        # a word split in two
        if i + 1 < n:
            a, b = short[i], short[i + 1]
            if 1 <= len(a) <= 4 and 1 <= len(b) <= 4 and len(a + b) >= 4 and not isBadWord(a) and not isBadWord(b) and isBadWord(a + b):
                bad.update((i, i + 1))
    return bad


def hasBadWord(text):
    return bool(badWordIndexes(text.split(' ')))


def maskText(text):
    """The text with every caught word replaced by \x07 characters (the chat shows those as garbled words)."""
    words = text.split(' ')
    bad = badWordIndexes(words)
    return ' '.join('' * len(w) if i in bad else w for i, w in enumerate(words)) if bad else text
