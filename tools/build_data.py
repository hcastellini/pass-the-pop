"""Build Pass the Pop's answer data from public datasets.

Usage: python3 -I tools/build_data.py <raw_dir> <classic_base.js> <classic_extra.txt> <out_dir>

Sources (downloaded into raw_dir, each in its own folder):
  wordfreq/large_en.msgpack.gz  word frequencies (wordfreq, CC BY-SA 4.0)
  enable/enable1.txt            ENABLE word list (public domain)
  cmudict/cmudict.dict          CMU Pronouncing Dictionary (BSD-style)
  geonames/cities15000.zip      GeoNames cities (CC BY 4.0)
  geonames/countryInfo.txt      GeoNames countries (CC BY 4.0)
  ssa/baby-names.csv            US Social Security baby names, top 1000 per year 1880-2008 (public domain)
  wikidata/*.json               movies, shows, games, music, people and characters (Wikidata, CC0; tools/fetch_lists.py)
"""
import sys, os, re, json, gzip, math, random, zipfile, csv, unicodedata, collections
import msgpack

raw, base_js, extra_txt, out = sys.argv[1:5]
os.makedirs(out, exist_ok=True)
random.seed(7)

def norm(s):
    s = unicodedata.normalize('NFD', s.lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    s = s.replace('++', ' plus plus ').replace('#', ' sharp ').replace('&', ' and ')
    s = re.sub(r"['’`.?]", '', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    s = re.sub(r'^(the|a|an) ', '', s)
    return s
def key(s): return norm(s).replace(' ', '')

BLOCK = {'sex','ass','tit','fag','cum','shit','dick','cock','porn','rape','nig','gay','kkk','fuck','fuk','cunt','slut','whore','bitch','nazi','kill','dead','die','drug','hell','damn','piss','poop','pee','fart','butt','boob','anal','anus','penis','vagina','sexy','hate','bomb','gun','war','fat','dumb','jew','jap','homo','negro','dyke'}

# ---------- word frequencies ----------
buckets = msgpack.load(gzip.open(f'{raw}/wordfreq/large_en.msgpack.gz', 'rb'), raw=False, strict_map_key=False)
assert buckets[0].get('format') == 'cB'
ZIPF = {}
for i, b in enumerate(buckets[1:]):
    for w in b:
        ZIPF.setdefault(w, round(9 - i / 100, 2))

def phrase_zipf(s):
    toks = re.findall(r"[a-z0-9']+", s.lower())
    if not toks: return 0.0
    inv = 0.0
    for t in toks:
        z = max(ZIPF.get(t, 0.5), 0.5)
        inv += 1 / 10 ** (z - 9)
    return round(math.log10(1 / inv) + 9, 1)

# ---------- dictionary ----------
WORDS = sorted({w.strip() for w in open(f'{raw}/enable/enable1.txt') if re.fullmatch(r'[a-z]{3,}', w.strip())})
WSET = set(WORDS)
WZ = {w: ZIPF.get(w, 0.0) for w in WORDS}
by_bucket = collections.defaultdict(list)
for w in WORDS: by_bucket[int(round(WZ[w] * 10))].append(w)
with open(f'{out}/words.txt', 'w') as f:
    for b in sorted(by_bucket, reverse=True): f.write(f'{b}\t{" ".join(by_bucket[b])}\n')
print('words', len(WORDS), 'with frequency', sum(1 for w in WORDS if WZ[w] > 0))

# ---------- classic categories ----------
html = open(base_js, encoding='utf-8').read()
cats = []
for m in re.finditer(r'\{q:"([^"]+)"(,p:1)?,\s*c:"([^"]*)",\s*u:"([^"]*)",\s*r:"([^"]*)"\}', html, re.S):
    cats.append({'q': m.group(1), 'f': 'p' if m.group(2) else '', 't': [m.group(3), m.group(4), m.group(5)]})
print('classic categories from classic_base.js', len(cats))
cur = None
for line in open(extra_txt, encoding='utf-8'):
    line = line.rstrip('\n')
    if line.startswith('## '):
        q, *parts = [x.strip() for x in line[3:].split('|')]
        cur = {'q': q, 'f': '', 't': ['', '', ''], 'wd': [], 'of': []}; cats.append(cur)
        for part in parts:
            if part.startswith('wd:'): cur['wd'] = [x.strip() for x in part[3:].split(',') if x.strip()]
            elif part.startswith('of:'): cur['of'] = [x.strip() for x in part[3:].split(';') if x.strip()]
            else: cur['f'] = ''.join(x.strip() for x in part.split(','))
    elif cur and re.match(r'^[cur]:', line):
        cur['t']['cur'.index(line[0])] += ',' + line[2:]
print('classic categories total', len(cats))

# Niche categories only show up with "Harder twists" on; some lists only feed bigger categories.
HARD_Q = {'Name a Greek letter', 'Name a NATO phonetic alphabet word', 'Name a Shakespeare play', 'Name a Roman emperor', 'Name a constellation',
          'Name a phobia', 'Name a type of cloud', 'Name a cut of meat', 'Name a cooking method', 'Name a fabric', 'Name a type of rock',
          'Name a philosopher', 'Name an English or British monarch', 'Name a Norse or Egyptian god', 'Name a Greek hero or monster',
          'Name a medieval weapon or piece of armor', 'Name a famous explorer', 'Name a classical composer', 'Name a word for a group of animals',
          'Name a landlocked country', 'Name a U.S. national park', 'Name a lake', 'Name a desert', 'Name a math term', 'Name a punctuation mark',
          'Name a landform', 'Name a shark', 'Name a snake', 'Name a cat breed', 'Name an Indian dish', 'Name a U.S. state capital',
          'Name a computer term', 'Name a programming language'}
UNION_ONLY = {'Name a social media app or website'}
WD_MERGE = {'Name a video game': ['games'], 'Name a Pokémon': ['pokemon']}
for c in cats:
    c.setdefault('wd', []); c.setdefault('of', [])
    if c['q'] in HARD_Q: c['f'] += 'h'
    if c['q'] in UNION_ONLY: c['f'] += 'z'
    if c['q'] in WD_MERGE: c['wd'] = WD_MERGE[c['q']]; c['f'] += 'b'
missing = (HARD_Q | UNION_ONLY | set(WD_MERGE)) - {c['q'] for c in cats}
assert not missing, missing

# ---------- Wikidata lists ----------
WD_BLOCK = {'sex', 'sexy', 'porn', 'porno', 'fuck', 'fucking', 'shit', 'cunt', 'nigger', 'nigga', 'fag', 'faggot', 'slut', 'whore', 'bitch',
            'bitches', 'cock', 'dick', 'pussy', 'penis', 'vagina', 'anal', 'orgasm', 'nude', 'naked', 'rape', 'hitler', 'nazi', 'erotic', 'hentai', 'xxx'}
def pokeapi_rows():
    """All Pokémon species from PokéAPI's tables; older generations count as more familiar."""
    gen = {r['id']: int(r['generation_id']) for r in csv.DictReader(open(f'{raw}/pokeapi/pokemon_species.csv', encoding='utf-8'))}
    out = {}
    for r in csv.DictReader(open(f'{raw}/pokeapi/pokemon_species_names.csv', encoding='utf-8')):
        if r['local_language_id'] != '9': continue
        g = gen.get(r['pokemon_species_id'], 9)
        out['pk' + r['pokemon_species_id']] = {'label': r['name'], 'sl': [0, 120, 70, 50, 40, 30, 26, 24, 22, 20][min(g, 9)], 'alt': [], 'mk': ''}
    return out
def wd_items(names, known, cap=4000):
    """Items from downloaded Wikidata lists, most covered first; skips anything already in `known` (keys)."""
    rows = {}
    for n in names:
        if n == 'pokemon' and os.path.exists(f'{raw}/pokeapi/pokemon_species_names.csv'):
            rows.update(pokeapi_rows()); continue
        path = f'{raw}/wikidata/{n}.json'
        if not os.path.exists(path): print('  missing', path); continue
        for qid, e in json.load(open(path, encoding='utf-8')).items():
            if qid not in rows or e['sl'] > rows[qid]['sl']: rows[qid] = e
    out = []
    for e in sorted(rows.values(), key=lambda e: -e['sl']):
        if len(out) >= cap: break
        lab = re.sub(r'\s*\([^)]*\)$', '', e['label']).strip()
        if not lab or len(lab) > 45 or re.fullmatch(r'Q\d+', lab) or not key(lab) or not re.search(r'[A-Za-z]', lab): continue
        if set(norm(lab).split()) & WD_BLOCK: continue
        al = [lab]
        if e.get('mk') and norm(lab).startswith(norm(e['mk']) + ' '): al.append(lab[len(e['mk']):].strip())
        m = re.match(r'(.+) (II|III|IV|2|3|4)$', lab)
        if m: al.append(m.group(1) + ' ' + {'II': '2', 'III': '3', 'IV': '4', '2': 'II', '3': 'III', '4': 'IV'}[m.group(2)])
        if ':' in lab:
            tail = lab.split(':', 1)[1].strip()
            if len(tail.split()) >= 2 or len(tail) >= 6: al.append(tail)
        for a in e.get('alt', []):
            a = re.sub(r'\s*\([^)]*\)$', '', a).strip()
            if 2 <= len(a) <= 40 and key(a) and re.search(r'[A-Za-z]', a) and not (set(norm(a).split()) & WD_BLOCK): al.append(a)
        keys, al2 = set(), []
        for a in al:
            k = key(a)
            if k and k not in keys: keys.add(k); al2.append(a.replace('/', ' ').replace('|', ' ').replace(',', ' '))
        if keys & known: continue
        known |= keys
        z = round(min(6.5, 1.0 + 1.8 * math.log10(e['sl'] + 1)), 2)
        out.append(f'{"/".join(al2)}|{z}|{0 if e["sl"] >= 150 else 1}')
    return out
ROMAN = re.compile(r'^(i|ii|iii|iv|v|vi|vii|viii|ix|x|xi|xii|xiii|xiv|xv|xvi)$')
NOT_SURNAME = {'brothers', 'sisters', 'jr', 'sr', 'the', 'great', 'younger', 'elder', 'of', 'and', 'man', 'woman', 'king', 'queen'}
def add_surnames(items, n_hand=None):
    parsed = [it.split('|') for it in items]
    have = collections.Counter()
    for names, z, t in parsed:
        for a in names.split('/'): have[key(a)] += 1
    owner = collections.defaultdict(set)
    for n, (names, z, t) in enumerate(parsed):
        for a in names.split('/'):
            w = norm(a).split(' ')
            if len(w) >= 2 and len(w[-1]) >= 3 and not ROMAN.match(w[-1]) and w[-1] not in NOT_SURNAME: owner[w[-1]].add(n)
    out = []
    for n, (names, z, t) in enumerate(parsed):
        al = names.split('/')
        keys = {key(a) for a in al}
        for sn, who in owner.items():
            # a shared surname goes to the first (most famous) hand-listed owner, e.g. "Curry" -> Stephen Curry
            mine = who == {n} or (n_hand is not None and n == min(who) and n < n_hand and sum(1 for w in who if w < n_hand) == 1)
            if mine and sn not in keys and have[sn] == 0: al.append(sn); keys.add(sn)
        out.append(f'{"/".join(al)}|{z}|{t}')
    return out
# a union may reuse the prompt of a hand list (e.g. "Name an animal"): the hand list becomes its first part
for c in cats:
    if not c['of']: continue
    old = [d for d in cats if d is not c and d['q'] == c['q']]
    for d in old: d['q'] += ' (hand list)'; d['f'] += 'z'; c['of'].insert(0, d['q'])
classic = []
by_q = {c['q']: i for i, c in enumerate(cats)}
assert len(by_q) == len(cats), [q for q, n in collections.Counter(c['q'] for c in cats).items() if n > 1]
for c in cats:
    if c['of']:
        miss = [q for q in c['of'] if q not in by_q]
        assert not miss, (c['q'], miss)
        classic.append({'q': c['q'], 'f': c['f'] + 'u', 'of': [by_q[q] for q in c['of']]}); continue
    items, seen = [], set()
    for t, csvs in enumerate(c['t']):
        for e in csvs.split(','):
            e = e.strip().replace('?', '')
            if not e or e.endswith(' dup'): continue
            al = [a.strip() for a in e.split('/') if key(a.strip())]
            if not al or key(al[0]) in seen: continue
            seen.add(key(al[0]))
            z = max(phrase_zipf(a) for a in al)
            items.append(f'{"/".join(al)}|{z}|{t}')
    n_hand = None
    if c['wd']:
        # hand lists are written most common first: rank them by tier and position, above or among the Wikidata items
        top = {0: 6.5, 1: 5.0, 2: 4.0}
        items = [f'{it.rsplit("|", 2)[0]}|{round(top[int(it.rsplit("|", 1)[1])] - 0.002 * i, 3)}|{it.rsplit("|", 1)[1]}' for i, it in enumerate(items)]
        known = {key(a) for it in items for a in it.split('|')[0].split('/')}
        n_hand = len(items); items += wd_items(c['wd'], known, 1200 if 'z' in c['f'] else 4000)
        print(f'  {c["q"]}: {n_hand} hand + {len(items) - n_hand} from Wikidata')
    if 'p' in c['f']: items = add_surnames(items, n_hand)
    classic.append({'q': c['q'], 'f': c['f'], 'it': items})
json.dump(classic, open(f'{out}/classic.json', 'w'), separators=(',', ':'), ensure_ascii=False)
print('classic items', sum(len(c.get('it', [])) for c in classic), 'unions', sum(1 for c in classic if 'of' in c))

# ---------- rhymes ----------
pron = {}
for line in open(f'{raw}/cmudict/cmudict.dict', encoding='latin-1'):
    parts = line.split('#')[0].split()
    if len(parts) < 2: continue
    w = parts[0].lower()
    if '(' in w or w not in WSET or w in pron: continue
    pron[w] = parts[1:]
def rhyme_key(ph):
    idx = None
    for d in '12':
        for i in range(len(ph) - 1, -1, -1):
            if ph[i].endswith(d): idx = i; break
        if idx is not None: break
    if idx is None:
        for i in range(len(ph) - 1, -1, -1):
            if ph[i][-1].isdigit(): idx = i; break
    if idx is None: return None
    return ' '.join(re.sub(r'\d', '', p) for p in ph[idx:])
groups = collections.defaultdict(list)
for w, ph in pron.items():
    k = rhyme_key(ph)
    if k: groups[k].append(w)
rhymes = []
for k, ws in groups.items():
    seeds = sorted([w for w in ws if WZ[w] >= 4.2 and 3 <= len(w) <= 8 and w not in BLOCK], key=lambda w: -WZ[w])
    if not seeds: continue
    seed = seeds[0]
    rest = [w for w in ws if w != seed]
    common = sum(1 for w in rest if WZ[w] >= 3)
    if 15 <= len(rest) <= 400 and common >= 8:
        rhymes.append((seed, sorted(rest, key=lambda w: -WZ[w])))
rhymes.sort(key=lambda r: -WZ[r[0]])
rhymes = rhymes[:450]
with open(f'{out}/rhymes.txt', 'w') as f:
    for seed, ws in rhymes: f.write(seed + '\t' + ' '.join(ws) + '\n')
print('rhyme prompts', len(rhymes))

# ---------- word specs ----------
def counts(pred):
    ws = [w for w in WORDS if pred(w)]
    return len(ws), sum(1 for w in ws if WZ[w] >= 3.5)
def ok_sub(s): return not any(b in s for b in BLOCK if len(b) <= len(s)) and s not in BLOCK
pre, suf, con = collections.Counter(), collections.Counter(), collections.Counter()
pre_c, suf_c, con_c = collections.Counter(), collections.Counter(), collections.Counter()
for w in WORDS:
    c = WZ[w] >= 3.5
    for L in (2, 3):
        if len(w) > L: pre[w[:L]] += 1; pre_c[w[:L]] += c
    for L in (2, 3, 4, 5):
        if len(w) > L: suf[w[-L:]] += 1; suf_c[w[-L:]] += c
    subs = {w[i:i+L] for L in (2, 3) for i in range(len(w) - L + 1)}
    for s in subs: con[s] += 1; con_c[s] += c
def pick(cnt, cc, lo, hi, cmin, n, must=()):
    good = sorted(s for s in cnt if lo <= cnt[s] <= hi and cc[s] >= cmin and ok_sub(s))  # sorted, so the shuffle repeats from build to build
    keep = [s for s in must if s in good]
    rest = [s for s in good if s not in keep]
    random.shuffle(rest)
    return sorted(set(keep + rest[:max(0, n - len(keep))]))
wp = pick(pre, pre_c, 40, 3000, 15, 520, [p for p in pre if len(p) == 2])
ws_ = pick(suf, suf_c, 40, 3000, 15, 420, ['ily', 'ology', 'ness', 'ism', 'ship', 'ful', 'less', 'tion', 'ous', 'able', 'ible', 'ward', 'wise', 'hood', 'dom', 'ery', 'ify', 'ize', 'ette', 'esque', 'phobia', 'logy', 'ster', 'ling', 'some', 'ock', 'ump', 'oon', 'ight', 'ough'])
hidden = ['cat','dog','rat','bat','ant','bee','owl','pig','hen','ape','cow','yak','elk','eel','emu','ram','ewe','fox','arm','leg','ear','eye','lip','toe','hip','rib','car','bus','sun','sea','ice','art','one','two','ten','six','man','men','pen','pan','pot','tea','oil','red','tin','gold','star','moon','rain','bow','ink','oak','elm','pea','yam','fig','nut','egg','ham','jam','pie','cake']
con_must = [h for h in hidden]
wc = pick(con, con_c, 30, 2500, 12, 560, con_must)
# hidden words may fall outside the generic limits; check them separately
for h in hidden:
    n, c = counts(lambda w, h=h: h in w and w != h)
    if 25 <= n <= 4000 and c >= 8 and h not in wc: wc.append(h)
wc = sorted(set(wc))
print('word specs: prefixes', len(wp), 'suffixes', len(ws_), 'contains', len(wc))
COMMON = [w for w in WORDS if WZ[w] >= 3.3]
def easy_words(specs, test, need=45):
    out_ = []
    for x in specs:
        n_ = sum(1 for w in COMMON if test(w, x))
        if n_ >= need: out_.append(x)
    return out_
wpe = easy_words(wp, lambda w, x: w.startswith(x) and w != x)
# endings people recognise as word parts; "contains" only for hidden real words like CAT or SUN
NICE_END = set('ing ly ness ful less tion able er est ish ous ment ity ize ology ship hood ist ism ward ock ack ight ake all ell ill ow own ank ink ump ash ain ear ound oon ook ick ag ap at ay ie ies ic al ary ory ive ant ent ance ence age ure ite ine ade ide ose on en an ar or le ey dom ster ling ette ify ily ally ious ical ed y es ers ings'.split())
wse = easy_words([x for x in ws_ if x in NICE_END], lambda w, x: w.endswith(x) and w != x)
wce = easy_words([x for x in wc if x in WSET], lambda w, x: x in w and w != x, 25)
print('easy word prompts: prefixes', len(wpe), 'suffixes', len(wse), 'contains', len(wce))

wl = []
for n in range(4, 9):
    cnt, com = collections.Counter(), collections.Counter()
    for w in WORDS:
        if len(w) != n: continue
        for L in (1, 2):
            cnt[w[:L]] += 1; com[w[:L]] += WZ[w] >= 3.5
    wl += [[n, x] for x, c in cnt.items() if 25 <= c <= 400 and com[x] >= 10 and ok_sub(x)]
random.shuffle(wl); wl = sorted(wl[:320])
cnt, com = collections.Counter(), collections.Counter()
for w in WORDS:
    cnt[w[0] + w[-1]] += 1; com[w[0] + w[-1]] += WZ[w] >= 3.5
wb = sorted(x for x, c in cnt.items() if 40 <= c <= 3000 and com[x] >= 15)
print('word specs: length+start', len(wl), 'start+end', len(wb))
sig = collections.defaultdict(list)
for w in WORDS:
    if 4 <= len(w) <= 9: sig[''.join(sorted(w))].append(w)
def subwords(seed):
    found, n = set(), len(seed)
    for m in range(1, 1 << n):
        if bin(m).count('1') < 4: continue
        k = ''.join(sorted(seed[i] for i in range(n) if m >> i & 1))
        if k in sig: found.update(sig[k])
    found.discard(seed); return found
SEED_BLOCK = set('breasts genocide execution infected poisoning criminals weapons treason diabetes suffering madness offensive socialist fighter detention obsession mentally suspect attorneys revenues taxpayer lawyers ministers testimony treasury artillery marines patriots raiders veterans prisoner prisoners murdered murders killing killer shooting violence violent terrorist terrorism abortion alcohol cocaine heroin smoking suicide naked divorce dying deaths diseases cancer tumor'.split())
wlet = []
for w in WORDS:
    if not (7 <= len(w) <= 9) or WZ[w] < 3.8 or not ok_sub(w) or len(set(w)) < 6 or w in SEED_BLOCK: continue
    sw = subwords(w); known = sum(1 for x in sw if WZ[x] >= 3)
    if 20 <= known <= 160 and len(sw) <= 700: wlet.append(w)
random.shuffle(wlet); wlet = sorted(wlet[:240])
wd, wt = [], []
for L in 'abcdefghijklmnopqrstuvwxyz':
    d = [w for w in WORDS if len(w) >= 4 and w[0] == L and WZ.get(w[1:], 0) >= 2.5]
    if sum(WZ[w] >= 3.5 for w in d) >= 15: wd.append(L)
    t = [w for w in WORDS if len(w) >= 4 and w[-1] == L and WZ.get(w[:-1], 0) >= 2.5]
    if L != 's' and sum(WZ[w] >= 3.5 for w in t) >= 15: wt.append(L)
print('letter puzzles: from-the-letters', len(wlet), 'drop-first', wd, 'drop-last', wt)

# special filters (keep the order in sync with WX in index.html)
def alpha_order(w): return len(w) >= 4 and list(w) == sorted(w)
def rev_alpha(w): return len(w) >= 4 and list(w) == sorted(w, reverse=True)
VOW = set('aeiou')
NUMS = ['one','two','three','four','five','six','seven','eight','nine','ten']
SPECIAL = [
    lambda w: re.search(r'(.)\1.*(.)\2', w),
    lambda w: VOW <= set(w),
    lambda w: 'y' in w and not (set(w) & VOW),
    lambda w: re.search(r'q(?!u)', w),
    lambda w: re.search(r'[aeiou]{3}', w),
    lambda w: re.search(r'[^aeiouy]{4}', w),
    alpha_order,
    lambda w: len(w) >= 3 and w[::-1] != w and w[::-1] in WSET,
    lambda w: len(w) >= 3 and w[::-1] == w,
    lambda w: ('s' + w) in WSET,
    lambda w: len(w) >= 4 and w[1:] in WSET,
    lambda w: 'z' in w and w.count('z') >= 2,
    lambda w: re.search(r'(.)\1$', w),
    lambda w: len(w) >= 7 and sum(ch in VOW for ch in w) == 1,
    lambda w: any(n in w for n in NUMS) and w not in NUMS,
    rev_alpha,
    lambda w: len(w) >= 6 and any(w[:i] in WSET and w[i:] in WSET for i in range(3, len(w) - 2)),
    lambda w: w[0] == w[-1] and len(w) >= 5 and w.count(w[0]) >= 3,
    lambda w: len(w) >= 3 and w.endswith(w[:2]) and len(w) >= 5,
    lambda w: len(w) >= 12,
    lambda w: re.fullmatch(r'[^e]+', w) is not None and len(w) >= 9,
    lambda w: re.search(r'(.)\1(.)\2', w),
    lambda w: re.search(r'[jqxz].*[jqxz]', w),
    lambda w: ('un' + w) in WSET,
    lambda w: (w + 'ly') in WSET and len(w) >= 4,
]
wx = []
for i, f in enumerate(SPECIAL):
    n, c = counts(f)
    keepit = 15 <= n <= 40000 and c >= 6
    print(f'  special {i:2d}: {n:6d} words, {c:4d} common {"ok" if keepit else "DROP"}')
    if keepit: wx.append(i)

# ---------- countries ----------
ci = {}
for line in open(f'{raw}/geonames/countryInfo.txt', encoding='utf-8'):
    if line.startswith('#'): continue
    p = line.rstrip('\n').split('\t')
    ci[p[0]] = {'name': p[4], 'cap': p[5], 'pop': int(p[7] or 0), 'cont': p[8], 'nb': [x for x in p[17].split(',') if x] if len(p) > 17 else []}
country_cat = next(c for c in classic if c['q'] == 'Name a country')  # plain hand list
MANUAL = {'united states': 'US', 'united kingdom': 'GB', 'czech republic': 'CZ', 'congo': 'CG', 'democratic republic of the congo': 'CD', 'ivory coast': 'CI', 'east timor': 'TL', 'vatican city': 'VA', 'eswatini': 'SZ', 'cape verde': 'CV', 'myanmar': 'MM', 'micronesia': 'FM', 'north macedonia': 'MK', 'south korea': 'KR', 'north korea': 'KP', 'netherlands': 'NL', 'kosovo': 'XK', 'sao tome and principe': 'ST', 'saint kitts and nevis': 'KN', 'saint lucia': 'LC', 'saint vincent and the grenadines': 'VC', 'bosnia and herzegovina': 'BA', 'trinidad and tobago': 'TT', 'antigua and barbuda': 'AG', 'gambia': 'GM', 'bahamas': 'BS', 'turkey': 'TR', 'palestine': 'PS'}
geo_by_key = {key(v['name']): cc for cc, v in ci.items()}
countries, unmatched = [], []
for it in country_cat['it']:
    names, z, t = it.split('|')
    al = names.split('/')
    cc = MANUAL.get(al[0]) or next((geo_by_key[key(a)] for a in al if key(a) in geo_by_key), None)
    if not cc:
        unmatched.append(al[0]); continue
    countries.append((cc, names, ci[cc]['cont'], ci[cc]['nb'], z, t))
EXTRA_CC = {'england': ('ENG', 'WLS,SCT'), 'scotland': ('SCT', 'ENG'), 'wales': ('WLS', 'ENG'), 'northern ireland': ('NIR', 'IE')}
for it in country_cat['it']:
    names, z, t = it.split('|')
    if names.split('/')[0] in EXTRA_CC:
        cc, nb = EXTRA_CC[names.split('/')[0]]
        countries.append((cc, names, 'EU', nb.split(','), z, t)); unmatched.remove(names.split('/')[0])
print('countries matched', len(countries), 'unmatched (no ISO code):', unmatched)
ccs = {c[0] for c in countries} - {'ENG', 'SCT', 'WLS', 'NIR'}
cap_cat = next(c for c in classic if c['q'] == 'Name a capital city')
cap_by_key = {}
for it in cap_cat['it']:
    names, z, t = it.split('|')
    for a in names.split('/'): cap_by_key.setdefault(key(a), (names.split('/'), float(z), int(t)))
EXTRA_CAP = {'ENG': 'London', 'SCT': 'Edinburgh', 'WLS': 'Cardiff', 'NIR': 'Belfast'}
ncap = 0
with open(f'{out}/countries.txt', 'w') as f:
    for cc, names, cont, nb, z, t in countries:
        cap = EXTRA_CAP.get(cc) or ci.get(cc, {}).get('cap', '')
        capcol = ''
        if cap:
            hit = cap_by_key.get(key(cap))
            al = [cap] + [a for a in (hit[0] if hit else []) if key(a) != key(cap)]
            cz = max(phrase_zipf(a) for a in al)
            capcol = f'{"/".join(al)}|{cz}|{hit[2] if hit else 2}'; ncap += 1
        else:
            capcol = '||'
        f.write(f'{cc}|{names}|{cont}|{",".join(x for x in nb if x in ccs or len(x) == 3)}|{z}|{t}|{capcol}\n')
print('capitals', ncap)

# ---------- cities ----------
ADM = {
 'US': dict(AL='Alabama', AK='Alaska', AZ='Arizona', AR='Arkansas', CA='California', CO='Colorado', CT='Connecticut', DE='Delaware', FL='Florida', GA='Georgia (U.S. state)', HI='Hawaii', ID='Idaho', IL='Illinois', IN='Indiana', IA='Iowa', KS='Kansas', KY='Kentucky', LA='Louisiana', ME='Maine', MD='Maryland', MA='Massachusetts', MI='Michigan', MN='Minnesota', MS='Mississippi', MO='Missouri', MT='Montana', NE='Nebraska', NV='Nevada', NH='New Hampshire', NJ='New Jersey', NM='New Mexico', NY='New York State', NC='North Carolina', ND='North Dakota', OH='Ohio', OK='Oklahoma', OR='Oregon', PA='Pennsylvania', RI='Rhode Island', SC='South Carolina', SD='South Dakota', TN='Tennessee', TX='Texas', UT='Utah', VT='Vermont', VA='Virginia', WA='Washington State', WV='West Virginia', WI='Wisconsin', WY='Wyoming'),
 'CA': {'01': 'Alberta', '02': 'British Columbia', '03': 'Manitoba', '04': 'New Brunswick', '05': 'Newfoundland and Labrador', '07': 'Nova Scotia', '08': 'Ontario', '10': 'Quebec', '11': 'Saskatchewan'},
 'AU': {'02': 'New South Wales', '04': 'Queensland', '05': 'South Australia', '07': 'Victoria (Australia)', '08': 'Western Australia'},
 'GB': {'ENG': 'England', 'SCT': 'Scotland', 'WLS': 'Wales', 'NIR': 'Northern Ireland'},
}
ADM_CC = set(ADM)
def alt_zipf(a):
    low = a.lower()
    if ' ' in low: return phrase_zipf(low)
    plain = ''.join(c for c in unicodedata.normalize('NFD', low) if unicodedata.category(c) != 'Mn')
    return max(ZIPF.get(low, 0), ZIPF.get(plain, 0))
def latin_name(a):
    if not (3 <= len(a) <= 30) or a.isupper() or not a[:1].isupper(): return False
    s2 = ''.join(c for c in unicodedata.normalize('NFD', a) if unicodedata.category(c) != 'Mn')
    return re.fullmatch(r"[A-Za-z][A-Za-z '\-.]*", s2) is not None
zf = zipfile.ZipFile(f'{raw}/geonames/cities15000.zip')
rows = [l.split('\t') for l in zf.read('cities15000.txt').decode('utf-8').splitlines()]
cities = {}
for r in rows:
    name, ascii_, cc, fcode, pop = r[1], r[2], r[8], r[7], int(r[14] or 0)
    if not name or re.search(r'[0-9()]', name): continue
    if fcode in ('PPLX', 'PPLH', 'PPLQ', 'PPLW', 'STLMT') or name.endswith('-ku'): continue
    if re.match(r'(Circoiscrizione|Sector|District of|Municipio|Arrondissement)\b', name): continue
    alias = ''
    m = re.match(r'(.+)-(shi|machi)$', name)
    if m: alias, name = name, m.group(1); ascii_ = re.sub(r'-(shi|machi)$', '', ascii_)
    adm = r[10] if cc in ADM_CC else ''
    k = (key(name), cc, adm)
    if k in cities: cities[k][3] += pop; continue
    al = [a for a in (ascii_, alias) if a and key(a) != key(name)]
    if pop >= 300000:
        seen_k = {key(name)} | {key(a) for a in al}
        cand = {a.strip() for a in r[3].split(',') if latin_name(a.strip()) and len(a.strip()) >= 4}
        scored = sorted(((alt_zipf(a), a) for a in cand), reverse=True)
        for z_, a in scored:
            if len(al) >= 8 or z_ < 1.8: break
            if key(a) not in seen_k: al.append(a); seen_k.add(key(a))
    cities[k] = [name, '/'.join(dict.fromkeys(al)), cc, pop, adm]
cl = sorted(cities.values(), key=lambda c: -c[3])
with open(f'{out}/cities.txt', 'w') as f:
    for name, a, cc, pop, adm in cl: f.write(f'{name}|{a}|{cc}|{int(float("%.2g" % pop))}' + (f'|{adm}' if adm else '') + '\n')
by_adm = collections.Counter((c[2], c[4]) for c in cl if c[4])
st = sorted([f'{cc}-{a}', ADM[cc][a]] for (cc, a), n in by_adm.items() if n >= 15 and a in ADM.get(cc, {}))
print('state/province prompts', len(st))
big = [c for c in cl if c[3] >= 50000]
by_cc = collections.Counter(c[2] for c in big)
gc = sorted(cc for cc, n in by_cc.items() if n >= 15)
by_cc100 = collections.Counter(c[2] for c in cl if c[3] >= 100000)
# countries whose cities most players can name; the rest are "harder"
WELL_KNOWN = {'US', 'CA', 'MX', 'BR', 'AR', 'CO', 'CL', 'PE', 'GB', 'IE', 'FR', 'DE', 'IT', 'ES', 'PT', 'NL', 'BE', 'CH', 'AT', 'SE', 'NO',
              'PL', 'GR', 'TR', 'RU', 'UA', 'CN', 'JP', 'KR', 'IN', 'PH', 'TH', 'VN', 'ID', 'AU', 'NZ', 'ZA', 'EG', 'NG', 'PK'}
gce = sorted(cc for cc in gc if cc in WELL_KNOWN)
print('easy city-in-country prompts', len(gce), gce)
first = lambda s: key(s)[:1]
gl = sorted(L for L, n in collections.Counter(first(c[0]) for c in big).items() if n >= 30 and L.isalpha())
gcl = []
for cc in gc:
    if by_cc[cc] < 150: continue
    lc = collections.Counter(first(c[0]) for c in big if c[2] == cc)
    gcl += [[cc, L] for L, n in lc.items() if n >= 12 and L.isalpha()]
print('cities', len(cl), 'city-in-country prompts', len(gc), 'letter prompts', len(gl), 'country+letter prompts', len(gcl))

# ---------- names ----------
nm = collections.defaultdict(lambda: [0.0, 0.0])
for r in csv.DictReader(open(f'{raw}/ssa/baby-names.csv')):
    nm[r['name']][0 if r['sex'] == 'girl' else 1] += float(r['percent'])
with open(f'{out}/names.txt', 'w') as f:
    for n, (wf, wm) in sorted(nm.items(), key=lambda kv: -max(kv[1])):
        f.write(f'{n}|{round(wf * 1e4)}|{round(wm * 1e4)}\n')
def name_specs(sex):
    ns = [n for n, w in nm.items() if w[sex] * 1e4 >= 1]
    starts = sorted(L for L, c in collections.Counter(n[0].lower() for n in ns).items() if c >= 25)
    ends = collections.Counter()
    for n in ns:
        for L in (1, 2, 3):
            if len(n) > L + 1: ends[n[-L:].lower()] += 1
    good = [e for e, c in ends.items() if c >= 25 and ok_sub(e)]
    good.sort(key=lambda e: (-len(e), -ends[e]))
    return starts, sorted(good[:36])
nf, nfe = name_specs(0)
nmm, nme = name_specs(1)
uni = [n for n, (wf, wm) in nm.items() if min(wf, wm) / max(wf, wm) >= 0.15 and min(wf, wm) >= 0.02]
nw = sorted(n for n, (wf, wm) in nm.items() if (wf + wm) * 1e4 >= 50 and n.lower() in WSET and WZ.get(n.lower(), 0) >= 3.2 and n.lower() not in BLOCK)
print('names that are also words', len(nw), nw[:12])
print('names', len(nm), 'girl letters', len(nf), 'girl endings', len(nfe), 'boy letters', len(nmm), 'boy endings', len(nme), 'unisex', len(uni))

# ---------- specs ----------
THE = {'US', 'GB', 'NL', 'PH', 'AE', 'CD', 'CG', 'CF', 'DO', 'CZ', 'BS', 'GM', 'MV', 'VA', 'SB', 'MH', 'KM', 'SC'}
ccn = {cc: (('the ' if cc in THE else '') + ci[cc]['name']) for cc in sorted(set(gc) | ccs) if cc in ci}
gb = sorted(c[0] for c in countries if len([x for x in c[3] if x in ccs]) >= 4)
specs = {'wp': wp, 'ws': ws_, 'wc': wc, 'wpe': wpe, 'wse': wse, 'wce': wce, 'gce': gce, 'wx': wx, 'gc': gc, 'gl': gl, 'gcl': gcl, 'gb': gb,
         'nf': nf, 'nm': nmm, 'nfe': nfe, 'nme': nme, 'ccn': ccn, 'wl': wl, 'wb': wb, 'nw': nw, 'wm': wlet, 'wd': wd, 'wt': wt, 'st': st}
# ---------- how many answers most players would know, per prompt ----------
# The game uses these counts to keep "Harder twists" about equally hard, and moves prompts
# with too few well-known answers (like cities in Zambia) to the "Expert" group.
KW = [w for w in WORDS if WZ[w] >= 3.5]
pre_k, suf_k, con_k, len_k, be_k, sig_k = (collections.Counter() for _ in range(6))
for w in KW:
    for L in (2, 3):
        if len(w) > L: pre_k[w[:L]] += 1
    for L in (2, 3, 4, 5):
        if len(w) > L: suf_k[w[-L:]] += 1
    for x in {w[i:i + L] for L in (2, 3, 4) for i in range(len(w) - L + 1)} - {w}: con_k[x] += 1
    for L in (1, 2): len_k[(len(w), w[:L])] += 1
    if len(w) >= 3: be_k[w[0] + w[-1]] += 1
    if 4 <= len(w) <= 9: sig_k[''.join(sorted(w))] += 1
def known_sub(seed):
    sigs, n = set(), len(seed)
    for m in range(1, 1 << n):
        if bin(m).count('1') >= 4: sigs.add(''.join(sorted(seed[i] for i in range(n) if m >> i & 1)))
    return sum(sig_k[x] for x in sigs) - (WZ[seed] >= 3.5)
def kw(pred): return sum(1 for w in KW if pred(w))
def famous_city(name, pop):
    """Rough "most players could name it": very big, or a one-word name that English text mentions often.
    Ordinary words (Nice, Reading) and multi-word names (Can Tho) say little through word frequency, so those need size."""
    if pop >= 2_000_000: return True
    k = ''.join(c for c in unicodedata.normalize('NFD', name.lower()) if unicodedata.category(c) != 'Mn')
    if ' ' in k or '-' in k: return pop >= 1_000_000
    return pop >= 100_000 and k not in WSET and ZIPF.get(k, 0) >= 2.8
FAMOUS = [(key(name), cc, adm, first(name)) for name, a, cc, pop, adm in cl if famous_city(name, pop)]
def kc(group):
    seen = collections.defaultdict(set)
    for k_, cc, adm, L in FAMOUS: seen[group(cc, adm, L)].add(k_)
    return lambda g: len(seen.get(g, ()))
k_cc, k_L, k_ccL, k_st = kc(lambda c, a, L: c), kc(lambda c, a, L: L), kc(lambda c, a, L: (c, L)), kc(lambda c, a, L: f'{c}-{a}')
K = {
    'wp': [pre_k[x] for x in wp], 'ws': [suf_k[x] for x in ws_], 'wc': [con_k[x] for x in wc],
    'wl': [len_k[(n, x)] for n, x in wl], 'wb': [be_k[x] for x in wb], 'wm': [known_sub(x) for x in wlet],
    'wd': [kw(lambda w, L=L: len(w) >= 4 and w[0] == L and WZ.get(w[1:], 0) >= 3.5) for L in wd],
    'wt': [kw(lambda w, L=L: len(w) >= 4 and w[-1] == L and WZ.get(w[:-1], 0) >= 3.5) for L in wt],
    'wx': [kw(lambda w, i=i: bool(SPECIAL[i](w))) for i in wx],
    'gc': [k_cc(cc) for cc in gc], 'gl': [k_L(L) for L in gl], 'gcl': [k_ccL((cc, L)) for cc, L in gcl], 'st': [k_st(k) for k, lab in st],
}
specs['k'] = K
for name_, xs in [('gc', gc), ('st', [k for k, _ in st])]:
    print(f'  known cities, {name_}:', ', '.join(f'{x} {n}' for x, n in sorted(zip(xs, K[name_]), key=lambda t: t[1])[:12]), '...',
          ', '.join(f'{x} {n}' for x, n in sorted(zip(xs, K[name_]), key=lambda t: t[1])[-6:]))
json.dump(specs, open(f'{out}/specs.json', 'w'), separators=(',', ':'))

# ---------- tier report ----------
CUT = [.5, .8, .95, .99]
def tiers(weights):
    order = sorted(range(len(weights)), key=lambda i: -weights[i]); tot = sum(weights); c = 0; out_ = [0] * len(weights)
    for i in order:
        m = (c + weights[i] / 2) / tot
        out_[i] = next((k for k, t in enumerate(CUT) if m < t), 4); c += weights[i]
    return collections.Counter(out_)
def wtier(ws): return dict(sorted(tiers([10 ** WZ[w] for w in ws]).items()))
print('tier report (counts per tier 0..4):')
for s in ['ily', 'ology', 'ness']: print('  ends', s, wtier([w for w in WORDS if w.endswith(s)]))
for s in ['qu', 'sc']: print('  starts', s, wtier([w for w in WORDS if w.startswith(s)]))
print('  rhymes', rhymes[0][0], wtier(rhymes[0][1]))
print('  cities IT', dict(sorted(tiers([c[3] for c in cl if c[2] == 'IT']).items())))
an = next(c for c in classic if c['q'] == 'Name an animal (hand list)')
print('  animals', dict(sorted(tiers([10 ** float(i.split('|')[1]) for i in an['it']]).items())))
for f in os.listdir(out): print(f'  {f}: {os.path.getsize(os.path.join(out, f)) / 1024:.0f} KB')
