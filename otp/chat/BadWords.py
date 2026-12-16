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
_STRONG = _dec(['nefrubyr', 'nffonat', 'nffshxxn', 'nffubyr', 'nffznfgre', 'nffzhapu', 'nffjubyr', 'nffjvcr', 'onyyfnpx', 'onfgneq', 'orfgvnyvgl', 'ovngpu', 'ovtgvgf', 'ovgpu', 'oybjwbo', 'obyybpx', 'obare', 'ohxxnxr', 'ohyyfuvg', 'ohggubyr', 'ohggcyht', 'ohggfrk', 'pnecrgzhapure', 'puvyqcbea', 'pyvgbevf', 'pyvgbehf', 'pbpxoybpx', 'pbpxsnpr', 'pbpxurnq', 'pbpxubyfgre', 'pbpxxabpxre', 'pbpxzhapu', 'pbpxzhapure', 'pbpxfhpx', 'pbpxfhxn', 'pbpxfhxxn', 'pbxzhapure', 'pbxfhpxn', 'pbexfhpxre', 'phzfubg', 'phavyvathf', 'phavyyvathf', 'phaavyvathf', 'phag', 'ploreshp', 'qvpxont', 'qvpxqvccre', 'qvpxsyvccre', 'qvpxurnq', 'qvpxevccre', 'qvpxfvccre', 'qvpxjrrq', 'qvpxjuvccre', 'qvpxmvccre', 'qvyqb', 'qvcfuvg', 'qbaxrlevoore', 'qbhpuront', 'qlxr', 'rwnphyng', 'rwnxhyngr', 'sntt', 'snttvg', 'snttbg', 'snaalonaqvg', 'snegxabpxre', 'shpx', 'shpxjvg', 'shqtrcnpxre', 'shxjuvg', 'shxjvg', 'tnatonat', 'tnlfrk', 'tbyqrafubjre', 'unaqwbo', 'uneqpberfrk', 'uragnv', 'uvgyre', 'ubefrfuvg', 'ubgfrk', 'vaprfg', 'wnpxnff', 'wnpxbss', 'wrexbss', 'wvmm', 'xabournq', 'xabowbpxl', 'xabowbxrl', 'yrmovna', 'znfgreong', 'znfgheong', 'zbyrfg', 'zbgureshpx', 'anmv', 'avtt', 'avttn', 'avttre', 'abournq', 'abowbpxl', 'abowbxrl', 'betnfz', 'crqbcuvy', 'cravf', 'cubarfrk', 'cvyybjovgre', 'cbea', 'chffl', 'enturnq', 'encvfg', 'ergneq', 'evzwnj', 'evzwbo', 'ehzcenzzre', 'furznyr', 'fuvg', 'fyhg', 'fzrtzn', 'gvggljnax', 'gvgjnax', 'gbjryurnq', 'genaal', 'gjng', 'intvan', 'ivoengbe', 'jnaxre', 'jrgonpx', 'juvgrcbjre', 'jubenyvpvbhf', 'juber', 'mbbcuvyr'])
# bad only as a whole word (they sit inside too many innocent words otherwise)
_EXACT = _dec(['nrbyhf', 'nubyr', 'nany', 'nanycebor', 'navyvathf', 'nahf', 'nerbyn', 'nerbyr', 'nevna', 'neefr', 'nefr', 'nelna', 'nff', 'nffonatrq', 'nffonatf', 'nffrf', 'nffshpx', 'nffshpxre', 'nffubyrf', 'nffjvcrf', 'nmm', 'onny', 'onyyont', 'onat', 'onatre', 'onfgneqf', 'ongneq', 'onjql', 'ornare', 'orneqrqpynz', 'ornfgvny', 'ornfgvnyvgl', 'orngpu', 'orrlbgpu', 'oryyraq', 'orbgpu', 'orfgvny', 'orgpu', 'orgpurf', 'orgpuf', 'ovzob', 'ovgpurq', 'ovgpure', 'ovgpuref', 'ovgpurf', 'ovgpuva', 'ovgpuvat', 'ovgpul', 'oybjwbof', 'obvax', 'obvbynf', 'obyybpxf', 'obyybx', 'obarq', 'obaref', 'obat', 'obbo', 'obbovrf', 'obbof', 'obbol', 'obbxl', 'obbbof', 'obbbbof', 'obbbbbof', 'obbbbbbbof', 'obbgrr', 'obbmre', 'obbml', 'obfbz', 'obfbzl', 'oenffvrer', 'oernfg', 'oernfgf', 'ohprgn', 'ohyvzvvp', 'ohyyfuvgf', 'ohyyfuvggrq', 'ohyygheqf', 'ohat', 'ohfgl', 'ohggshpx', 'ohggshpxre', 'ohggzhpu', 'ohggjnpx', 'pnubar', 'pnzrygbr', 'pneany', 'pnjx', 'preivk', 'puvrhe', 'puvrhfr', 'puvap', 'puvapf', 'puvax', 'pubqr', 'pubqrf', 'pvcn', 'pyvg', 'pyvgf', 'pyvggl', 'pahg', 'pbpnva', 'pbpnvar', 'pbpx', 'pbpxf', 'pbpxfhpxrq', 'pbpxfhpxre', 'pbpxfhpxvat', 'pbpxfhpxf', 'pbvgny', 'pbzzvr', 'pbaqbz', 'pbaaneq', 'pbaanffr', 'pbaar', 'pbba', 'pbbaf', 'pbk', 'penc', 'phreib', 'phz', 'phzzre', 'phzzvat', 'phzf', 'phzfubgf', 'phzfgnva', 'phaal', 'phagsnpr', 'phaguhagre', 'phagyvpx', 'phagyvpxre', 'phagyvpxvat', 'phagf', 'plnyvf', 'ploreshpx', 'ploreshpxrq', 'ploreshpxre', 'ploreshpxref', 'ploreshpxvat', 'qntb', 'qntbf', 'qnzzvg', 'qnza', 'qnzavg', 'qvpx', 'qvpxqnapvat', 'qvpxurnqf', 'qvpxvfu', 'qvqqyr', 'qvxr', 'qvyqbf', 'qvyvtns', 'qvyyjrrq', 'qvatyr', 'qvefn', 'qypx', 'qbttva', 'qbttvat', 'qbbshf', 'qbbfu', 'qbhpur', 'qbhpurontf', 'qbhpurl', 'qhpur', 'qhznff', 'qhzonffrf', 'qlxrf', 'rwnphyngr', 'rwnphyngrq', 'rwnphyngrf', 'rwnphyngvat', 'rwnphyngvatf', 'rwnphyngvba', 'raphyre', 'raynetrzrag', 'rerpg', 'rebgvp', 'rffbuorr', 'rkgnpl', 'rkgnfl', 'snpx', 'snpxvrf', 'snpxl', 'snt', 'snttrq', 'snttvat', 'snttvgg', 'snttf', 'sntbg', 'sntbgf', 'sntf', 'snvt', 'snvtg', 'snaalsyncf', 'snaalshpxre', 'snall', 'snc', 'sngnff', 'sphx', 'sphxre', 'sphxvat', 'srpx', 'srpxre', 'srypu', 'srypure', 'srypuvat', 'sryyngr', 'sryyngvb', 'srygpu', 'srygpure', 'ssf', 'sshhppxx', 'suvgc', 'suevgc', 'svatreshpx', 'svatreshpxrq', 'svatreshpxre', 'svatreshpxref', 'svatreshpxvat', 'svatreshpxf', 'svfgrq', 'svfgshpx', 'svfgshpxrq', 'svfgshpxre', 'svfgshpxref', 'svfgshpxvat', 'svfgshpxvatf', 'svfgshpxf', 'svfgvat', 'svfgl', 'sybbml', 'sbnq', 'sbaqyr', 'sbbone', 'sbbx', 'sbbxre', 'sbbxyr', 'sberfxva', 'senpx', 'serrk', 'sevtt', 'sevttn', 'shone', 'shpxn', 'shpxnff', 'shpxrq', 'shpxre', 'shpxref', 'shpxsnpr', 'shpxurnq', 'shpxurnqf', 'shpxva', 'shpxvat', 'shpxvatf', 'shpxvatfuvgzbgureshpxre', 'shpxx', 'shpxxx', 'shpxzr', 'shpxahttrg', 'shpxahg', 'shpxbss', 'shpxf', 'shpxgneq', 'shpxhc', 'shpxjnq', 'shpxjuvg', 'shttbg', 'shx', 'shxre', 'shxxre', 'shxxva', 'shxf', 'shk', 'shkbe', 'sipx', 'skpx', 'tnr', 'tnv', 'tnatonatrq', 'tnatonatf', 'tnawn', 'tnl', 'tnlybeq', 'tnlf', 'trl', 'tvtbyb', 'tynaf', 'tbngfr', 'tbqnza', 'tbqnzavg', 'tbqqnz', 'tbqqnzzvg', 'tbqqnza', 'tbqqnzarq', 'tbanq', 'tbanqf', 'tbbx', 'tbbxf', 'tfcbg', 'tgsb', 'uror', 'urvy', 'urzc', 'urebva', 'urecrf', 'urecl', 'urfur', 'uvi', 'ubne', 'ubner', 'ubont', 'ubre', 'ubzb', 'ubzbrl', 'ubzbf', 'ubaxl', 'ubbpu', 'ubbxnu', 'ubbxre', 'ubbgpu', 'ubbgre', 'ubbgref', 'uber', 'ubeavrfg', 'ubeal', 'ubf', 'uhzcrq', 'uhzcvat', 'uhffl', 'ulzra', 'vaoerq', 'vawha', 'vfvf', 'wnpxubyr', 'wncf', 'wvfz', 'wvm', 'wvmz', 'wvmmrq', 'whaxvr', 'whaxl', 'xnjx', 'xvxr', 'xvxrf', 'xvaxl', 'xxx', 'xabornq', 'xaborq', 'xaboraq', 'xbpx', 'xbaqhz', 'xbaqhzf', 'xbbpu', 'xbbpurf', 'xbbgpu', 'xenhg', 'xhz', 'xhzzre', 'xhzzvat', 'xhzf', 'xhavyvathf', 'xlxr', 'xlf', 'ynovn', 'yrpu', 'yrcre', 'yrfovna', 'yrfovnaf', 'yrfobf', 'yrm', 'yrmovnaf', 'yrmob', 'yrmobbo', 'yrmobf', 'yrmmvr', 'yrmmvrf', 'yrmml', 'yznb', 'yzsnb', 'ybvaf', 'yfq', 'yhor', 'yhfg', 'yhfgvat', 'yhfgl', 'znzf', 'znevwhnan', 'znfbpuvfg', 'znffn', 'znfgreongr', 'znfgreongvat', 'znfgreongvba', 'znfgreongvbaf', 'znfgreoo', 'znfgheongr', 'znfgheongvat', 'znfgheongvba', 'zrafrf', 'zrafgehngr', 'zrafgehngvba', 'zreqr', 'zrgu', 'zvreqn', 'zvys', 'zbsb', 'zbbyvr', 'zbgunshpx', 'zbgunshpxn', 'zbgunshpxnf', 'zbgunshpxnm', 'zbgunshpxrq', 'zbgunshpxre', 'zbgunshpxref', 'zbgunshpxva', 'zbgunshpxvat', 'zbgunshpxvatf', 'zbgunshpxf', 'zbgureshpxn', 'zbgureshpxrq', 'zbgureshpxre', 'zbgureshpxref', 'zbgureshpxva', 'zbgureshpxvat', 'zbgureshpxvatf', 'zbgureshpxxn', 'zbgureshpxf', 'zgureshpxre', 'zgueshpxre', 'zgueshpxvat', 'zhss', 'zhgunsrpxre', 'zhgunshpxnm', 'zhgunshpxre', 'zhgunshpxxre', 'zhgureshpxre', 'zhgureshpxvat', 'zhgueshpxvat', 'anqf', 'anxrq', 'ancnyz', 'anmvfz', 'arteb', 'avt', 'avttnu', 'avttnf', 'avttnm', 'avttref', 'avttyr', 'avccyr', 'avccyrf', 'avdhr', 'avdhre', 'abbxl', 'ahqr', 'ahqrf', 'ahzoahgf', 'ahgfnpx', 'alzcub', 'bcvngr', 'bcvhz', 'betnfvz', 'betnfvzf', 'betnfzvp', 'betnfzf', 'betvrf', 'betl', 'binel', 'bihz', 'bihzf', 'cnqql', 'cnrqb', 'cnxv', 'cnagvr', 'cnagvrf', 'cnagl', 'cnfgvr', 'crpxre', 'crqb', 'crqbcuvyr', 'crqbcuvyvn', 'crqbcuvyvnp', 'crrcrr', 'cravny', 'cravyr', 'cravfshpxre', 'crlbgr', 'cunyyv', 'cunyyvp', 'cuhpx', 'cuhx', 'cuhxrq', 'cuhxvat', 'cuhxxrq', 'cuhxxvat', 'cuhxf', 'cuhd', 'cvtshpxre', 'cvzc', 'cvzcvf', 'cvaxb', 'cvff', 'cvffrq', 'cvffre', 'cvffref', 'cvffrf', 'cvffsyncf', 'cvffva', 'cvffvat', 'cvffbss', 'cbynpx', 'cbeab', 'cbeabtencul', 'cbeabf', 'cevpx', 'cevt', 'ceba', 'cebfgvghgr', 'cehqr', 'chor', 'chovp', 'chovf', 'chaxnff', 'chaxl', 'chff', 'chffr', 'chffv', 'chffvrf', 'chfflcbhaqre', 'chgnva', 'chgr', 'dhrns', 'dhrrs', 'dhrre', 'dhrreb', 'dhrref', 'dhvz', 'enpvfg', 'enpxjuber', 'enpl', 'encr', 'encrq', 'encre', 'encvat', 'enhapu', 'erpgny', 'erpghz', 'erpghf', 'errsre', 'errgneq', 'ervpu', 'ergneqrq', 'erihr', 'evzzvat', 'evfdhr', 'evgneq', 'ebsyznb', 'egneq', 'ehzwbo', 'fnqvfz', 'fnqvfg', 'fnynhq', 'fnybc', 'fnybcr', 'fnybcrevr', 'fpnt', 'fpnagvyl', 'fpuvmb', 'fpuybat', 'fpebng', 'fpebt', 'fpebg', 'fpebgr', 'fpebghz', 'fpehq', 'frnzra', 'frqhpr', 'frzra', 'frk', 'frkgvat', 'frkhny', 'frkhnyyl', 'frkl', 'funt', 'funttre', 'funttva', 'funttvat', 'funzrqnzr', 'fung', 'fuvgqvpx', 'fuvgr', 'fuvgrngre', 'fuvgrq', 'fuvgrl', 'fuvgsnpr', 'fuvgshpx', 'fuvgshyy', 'fuvgurnq', 'fuvgubyr', 'fuvgubhfr', 'fuvgvat', 'fuvgf', 'fuvgg', 'fuvggrq', 'fuvggre', 'fuvggvat', 'fuvggl', 'fxnt', 'fxnax', 'fyrnmr', 'fyrnml', 'fyhgqhzcre', 'fyhgxvff', 'fyhgf', 'fyhggl', 'fzhg', 'fzhggl', 'fahss', 'fbqbz', 'fbhfr', 'fbhfrq', 'fcnp', 'fcnfgvp', 'fcrez', 'fcvp', 'fcvpx', 'fcvx', 'fcvxf', 'fcbbtr', 'fchax', 'fgsh', 'fgvssl', 'fgbarq', 'fhzbsnovngpu', 'gnzcba', 'gneq', 'gnjqel', 'grnonttvat', 'grng', 'grrgf', 'grrm', 'grfgr', 'grfgrr', 'grfgrf', 'grfgvpny', 'grfgvpyr', 'grfgvf', 'gubg', 'gvg', 'gvgshpx', 'gvgv', 'gvgf', 'gvgg', 'gvggvrshpxre', 'gvggvrf', 'gvggl', 'gvgglshpx', 'gvgglshpxre', 'gbxr', 'gbffre', 'genzc', 'genaffrkhny', 'ghotvey', 'gjngurnq', 'gjngf', 'gjnggl', 'gjrrgre', 'gjhag', 'gjhagre', 'hevany', 'hevar', 'hgrehf', 'hmv', 'int', 'intin', 'inyvhz', 'ivnten', 'ivten', 'ivetva', 'ivkra', 'iyten', 'iblrhe', 'ihyin', 'jnat', 'jnax', 'jnaxvat', 'jnaxl', 'jnffubyr', 'jnffubyvr', 'jnffubyvfu', 'jrrq', 'jrravr', 'jrrjrr', 'jrvare', 'juvgrl', 'jubne', 'jubernyvpvbhf', 'juberq', 'jubersnpr', 'juberubccre', 'juberubhfr', 'juberf', 'jubevat', 'jvttre', 'jvyyvrf', 'jbzo', 'jbc', 'jgs', 'kengrq', 'kkk', 'lrnfgl', 'lboob'])
# innocent words that contain a bad one
_ALLOW = _dec(['avttyr', 'chfflpng', 'cnff', 'cnffntr', 'cnffratre', 'cravfgbar', 'crnpbpx', 'favttre', 'favttrevat', 'fhffrk', 'fphagubecr', 'frkgba', 'furyy', 'furyysvfu', 'fuvgnxr', 'fuvvgnxr', 'nanybt', 'nanylfg', 'nanylfvf', 'nanylmr', 'nffbpvngr', 'nffher', 'nffhzr', 'nffnffva', 'nffrff', 'nffrg', 'nffvfg', 'nffvta', 'oenff', 'onff', 'pbpxarl', 'pbpxcvg', 'pbpxgnvy', 'pbpxngbb', 'pbzcnff', 'pnany', 'pnffrggr', 'pynff', 'pynffvp', 'qvpxraf', 'rffrk', 'rzonffl', 'tenff', 'tynff', 'unapbpx', 'unenff', 'unffyr', 'znff', 'znffvir'])
# whole words that are never caught, even when an ending makes them look like a bad one (spaces ~ spac+es)
_OK = _dec(['nevnan', 'nevnaan', 'onananmvyyn', 'onatf', 'orgpun', 'oernfgrq', 'pehapuragnvy', 'qhpurff', "uvir'f", 'uvirf', 'ubfrq', 'ubfrf', 'yvtugjngre', 'zhssva', 'ebobareq', 'funttl', 'funggre', 'fahssl', "fcnpr'f", 'fcnprq', 'fcnpre', 'fcnpref', 'fcnprf', 'fcnprl', 'fcnpvat', 'fcvpr', 'fcvprf', 'fcvpl', 'fcvxrq', 'fcvxrf', 'fcvxvat', 'fchaxl', 'gneql', 'jrrqrq', 'jrrqvat', 'jrrqf', 'jbbc'])

# phrases that are bad as a whole (each word alone is fine)
_PHRASES = [tuple(w.translate(_ROT13) for w in p.split()) for p in ['nff ung', 'nff zhapu', 'oybj wbo', 'oybj wbof', 'oybj zr', 'ohaal shpxre', 'pnzry gbr', 'pnzry gbrf', 'pnecrg zhapure', 'pbpx fhpxre', 'pbzzvg fhvpvqr', 'qbttvr fglyr', 'qbttl fglyr', 'qbhpur jnssyr', 'qhzo nff', 's h p x', 's h p x r e', 'snaal onaqvg', 'shpx bss', 'shpx jnq', 'shqtr cnpxre', 'traqre qlfcubevn', 'tb qvr', 'tbq qnza', 'unat hefrys', 'unat lbhefrys', 'wrex bss', 'wvmm ont', 'xvyy hefrys', 'xvyy lbhe frys', 'xvyy lbhefrys', 'xarr tebjf', 'xabo raq', 'zngreany pbchyngbe', 'zbgure shpxre', 'zbgure shpxref', 'zbgure uhzcre', 'arpx lbhefrys', 'ahpxvat shgf', 'cnhier pba', 'cbepu zbaxrl', 'cbepu zbaxrlf', 'evz wbo', 'evz wbof', 'f uvg', 'fnaq avttre', 'fnaq avttref', 'fubbg lbhefrys', 'fyhg qrivy', 'gebh qh phy', 'junpx bss', 'junpxrq bss', 'junpxvat bss']]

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
        if w in _OK:
            return False
        if _test(w):
            return True
    return False


_NUMBER = re.compile(r'^(?:[1-9][0-9]{0,2}|1000)$')


def _isPlainNumber(word):
    """A typed number from 1 to 1000. Digits double as look-alike letters (455 reads as ass, 717 as tit), but a number on its
    own is just a number; digits spaced out among other pieces are still checked as before."""
    return bool(_NUMBER.match(word.strip(".,?!;:'\"()")))


def badWordIndexes(words):
    """Positions in a list of words that belong to a caught word: the word itself, and runs of short pieces that spell one
    when put together ('f u c k', 'fu ck')."""
    bad = set()
    n = len(words)
    for i, word in enumerate(words):
        if isBadWord(word) and not _isPlainNumber(word):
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
